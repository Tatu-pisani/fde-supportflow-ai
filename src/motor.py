"""Motor de clasificación. No registra solicitudes en el ERP."""
import json
import os
import time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Literal, Protocol

import openai
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

BASE = Path(__file__).resolve().parents[1]
PROMPT = Path(__file__).with_name("prompt.txt").read_text(encoding="utf8")
MODELO = "openai/gpt-oss-20b"


class Contrato(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Entrada(Contrato):
    id_correo: str = Field(pattern=r"^MSG-[0-9]{3,8}$")
    solicitante_id: str = Field(pattern=r"^USR-[0-9]{3,8}$")
    asunto: str = Field(min_length=1, max_length=160)
    mensaje: str = Field(min_length=5, max_length=4000)


class Categoria(str, Enum):
    software = "Software"
    hardware = "Hardware"
    cableado = "Cableado"
    impresora = "Impresora"


class Salida(Contrato):
    titulo: str = Field(min_length=3, max_length=100)
    descripcion: str = Field(min_length=5, max_length=200)
    equipo: str | None = Field(max_length=50)
    ubicacion: str | None = Field(max_length=60)
    estado: Literal["propuesta", "ambiguo", "fuera_de_alcance"]
    categoria: Categoria | None
    prioridad: int | None = Field(ge=0, le=5)
    confianza: float = Field(ge=0, le=1, allow_inf_nan=False)
    faltantes: list[Literal["equipo", "ubicacion", "categoria", "prioridad"]]
    requiere_humano: bool

    @model_validator(mode="after")
    def coherencia(self):
        if self.estado != "propuesta":
            if self.categoria is not None or self.prioridad is not None:
                raise ValueError("categoria y prioridad deben ser null para este estado")
        elif self.categoria is None:
            raise ValueError("categoria obligatoria para propuesta")
        faltan = [] if self.estado == "fuera_de_alcance" else [
            k for k in ("equipo", "ubicacion", "categoria", "prioridad")
            if getattr(self, k) in (None, "")]
        if sorted(faltan) != sorted(self.faltantes):
            raise ValueError("faltantes debe contener " + str(faltan))
        if (faltan or self.estado != "propuesta" or self.confianza < .8) and not self.requiere_humano:
            raise ValueError("requiere_humano debe ser true")
        return self


class Proveedor(Protocol):
    def consultar(self, mensajes: list) -> tuple[str, int, int, int]: ...


class GroqChat:
    pausa = True
    def __init__(self):
        self.cliente = openai.OpenAI(api_key=os.environ["GROQ_API_KEY"],
            base_url="https://api.groq.com/openai/v1", max_retries=0, timeout=50)

    def consultar(self, mensajes):
        schema = Salida.model_json_schema()
        definitions = schema.pop("$defs", {})
        # Los rangos y largos se validan en Pydantic tras recibir el JSON.
        def simplificar(obj):
            if isinstance(obj, dict):
                if "$ref" in obj:
                    return simplificar(definitions[obj["$ref"].split("/")[-1]])
                return {k: simplificar(v) for k,v in obj.items()
                        if k not in ("minLength","maxLength","minimum","maximum","title")}
            if isinstance(obj, list):
                return [simplificar(v) for v in obj]
            return obj
        r = self.cliente.chat.completions.create(
            model=MODELO, messages=mensajes, reasoning_effort="low",
            response_format={"type": "json_schema", "json_schema": {
                "name": "ticket", "strict": True, "schema": simplificar(schema)}})
        u = r.usage
        if not u:
            raise ValueError("sin_usage")
        return (r.choices[0].message.content or "", u.prompt_tokens, u.completion_tokens,
                getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0)


def motor(entrada: Entrada, proveedor: Proveedor):
    mensajes = [{"role": "system", "content": PROMPT},
                {"role": "user", "content": entrada.model_dump_json(include={"asunto", "mensaje"})}]
    inicio = time.perf_counter()
    entrada_n = salida_n = cache = 0
    errores = []
    salida = error = None
    for intento in (1, 2):
        try:
            texto, e, s, c = proveedor.consultar(mensajes)
        except openai.RateLimitError as exc:
            if getattr(proveedor, "pausa", False) is True and intento == 1:
                print("Límite de Groq. Esperando 65 segundos antes del último intento.")
                time.sleep(65)
                continue
            error = type(exc).__name__
            break
        except (openai.APIError, ValueError) as exc:
            error = type(exc).__name__ if isinstance(exc, openai.APIError) else "sin_usage"
            break
        entrada_n += e
        salida_n += s
        cache += c
        try:
            propuesta = Salida.model_validate_json(texto)
            fuente = (entrada.asunto + " " + entrada.mensaje).casefold()
            for campo in ("equipo", "ubicacion"):
                valor = getattr(propuesta, campo)
                if valor is not None and (not valor or valor.casefold() not in fuente):
                    raise ValueError(campo + " debe ser literal o null")
            salida = propuesta.model_dump(mode="json")
            break
        except ValidationError as exc:
            detalle = [{"campo": ".".join(map(str, f["loc"])) or "salida", "motivo": f["msg"]}
                       for f in exc.errors(include_input=False)]
        except ValueError as exc:
            detalle = [{"campo": str(exc).split()[0], "motivo": str(exc)}]
        errores.append(detalle)
        if intento == 2:
            error = "salida_invalida"
            break
        mensajes.append({"role": "user", "content": "Regenerá el JSON completo. Corregí " + json.dumps(detalle)})
    ms = round((time.perf_counter() - inicio) * 1000, 2)
    # https://console.groq.com/docs/model/openai/gpt-oss-20b
    costo = ((entrada_n-cache)*Decimal("0.17") + cache*Decimal("0.09")
             + salida_n*Decimal("0.36")) / 1_000_000
    completo = error in (None, "salida_invalida")
    return dict(id=entrada.id_correo, salida=salida, error=error, intentos=intento,
                requiere_humano=salida["requiere_humano"] if salida else True,
                validaciones=errores, tokens_entrada=entrada_n if completo else None,
                tokens_salida=salida_n if completo else None, cache=cache if completo else None,
                costo_usd=str(costo) if completo else None, latencia_ms=ms)


def ejecutar():
    load_dotenv(BASE / ".env")
    if not os.getenv("GROQ_API_KEY"):
        print('{"error":"Falta GROQ_API_KEY","requiere_humano":true}')
        return 1
    cliente = GroqChat()
    casos = json.loads((BASE / "consultas.json").read_text(encoding="utf8"))
    carpeta = BASE / "resultados"
    carpeta.mkdir(exist_ok=True)
    if len(casos) != 5:
        raise ValueError("Se requieren cinco consultas")
    filas = []
    for caso in casos:
        try:
            entrada = Entrada.model_validate(caso["entrada"])
        except ValidationError as exc:
            print(exc.json(include_input=False))
            return 1
        r = motor(entrada, cliente)
        s = r["salida"] or {}
        r["acierto"] = all(s.get(k) == v for k, v in caso["esperado"].items())
        r["asunto"] = entrada.asunto
        r["referencia"] = caso["esperado"]
        filas.append(r)
        print(json.dumps(r, ensure_ascii=False))
        if r["error"] and r["error"] != "salida_invalida":
            print("Revisá la clave, el saldo, el acceso al modelo y la conexión. No compartas tu clave.")
            break
    validas = [r for r in filas if r["costo_usd"] is not None]
    medias = {k: str(sum(Decimal(str(r[k])) for r in validas)/len(validas))
              for k in ("tokens_entrada","tokens_salida","costo_usd","latencia_ms")} if validas else {}
    clasif = [r for r in filas if r["referencia"]["estado"] == "propuesta"]
    resumen = dict(proveedor="Groq", modelo=MODELO, promedios=medias, n_medidos=len(validas),
                   exactos=sum(r["acierto"] for r in clasif), n_clasificables=len(clasif))
    print(json.dumps(resumen))
    if len(validas) != len(casos):
        (carpeta / "parcial.json").write_text(json.dumps(filas), encoding="utf8")
        return 1
    (carpeta / "mediciones.json").write_text(json.dumps(dict(resumen=resumen, filas=filas),
                                                        ensure_ascii=False, indent=2), encoding="utf8")
    return int(len(validas) != len(casos))


if __name__ == "__main__":
    raise SystemExit(ejecutar())
