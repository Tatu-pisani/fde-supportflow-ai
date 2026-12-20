import json
import unittest
from unittest.mock import Mock
import httpx
import openai
from src.motor import Entrada, motor, BASE, ValidationError

datos = json.loads((BASE/"casos.json").read_text(encoding="utf8"))
entrada = Entrada(**datos[0]["entrada"])


def respuesta(**cambios):
    d = dict(titulo="Acceso a Teams", descripcion="Falla de acceso a Teams",
             categoria="Software", prioridad=3, estado="propuesta", equipo="PC-101",
             ubicacion="Sede A", faltantes=[], confianza=.9, requiere_humano=False)
    return json.dumps(d | cambios), 100, 20, 10


def probar(*items):
    p = Mock()
    p.consultar.side_effect = items
    return motor(entrada,p)


class Pruebas(unittest.TestCase):
    def test_entrada(self):
        for c in datos:
            Entrada(**c["entrada"])
        with self.assertRaises(ValidationError):
            Entrada(**(entrada.model_dump() | {"mensaje":"    "}))
    def test_costo_cache(self):
        self.assertAlmostEqual(float(probar(respuesta())["costo_usd"]),.0000234)
    def test_reintento(self):
        p = Mock()
        p.consultar.side_effect = [respuesta(prioridad=6), respuesta()]
        r = motor(entrada,p)
        self.assertIn("prioridad",p.consultar.call_args.args[0][-1]["content"])
        self.assertEqual((r["intentos"],r["tokens_entrada"],r["error"]),(2,200,None))
    def test_doble_error(self):
        r = probar(respuesta(prioridad=6),respuesta(prioridad=6))
        self.assertEqual(r["error"],"salida_invalida")
        self.assertEqual(r["intentos"], 2)
        self.assertIsNone(r["salida"])
        self.assertTrue(r["requiere_humano"])
    def test_sin_inventar(self):
        self.assertIsNone(probar(*[respuesta(equipo="PC-999")]*2)["salida"])
    def test_estricto(self):
        for d in [dict(prioridad="1"),dict(requiere_humano="true"),dict(confianza=2),
                  dict(categoria="Otro"),dict(ubicacion=None)]:
            self.assertIsNone(probar(*[respuesta(**d)]*2)["salida"])
    def test_api(self):
        req = httpx.Request("POST","https://example.org")
        for exc in [openai.APITimeoutError(request=req),openai.APIConnectionError(request=req),
                    openai.RateLimitError("limite",response=httpx.Response(429,request=req),body=None)]:
            r = probar(exc)
            self.assertEqual((r["error"],r["intentos"],r["costo_usd"]),(type(exc).__name__,1,None))


if __name__ == "__main__":
    print("Error controlado con proveedor local")
    r = probar(respuesta(prioridad=6),respuesta(prioridad=6))
    print(json.dumps({k:r[k] for k in ("error","intentos","requiere_humano","validaciones")}))
    unittest.main()
