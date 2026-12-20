"""PDF PE2 generado exclusivamente a partir del lote medido por el motor."""
import json, textwrap
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from test_motor import probar, respuesta

out = Path("resultados")
data = json.loads((out/"mediciones.json").read_text(encoding="utf8"))
rows, s = data["filas"], data["resumen"]
if s.get("proveedor")!="Groq" or len(rows)!=5 or s["n_medidos"]!=5 or not any(r["salida"] for r in rows):
    raise SystemExit("Faltan cinco mediciones y al menos una respuesta válida.")
path=out/"FDE_PE2_Pisani_Tatiana.pdf"
pdf=Canvas(str(path),pagesize=A4)
pdf.setTitle("SupportFlow AI | PE2 | Tatiana Pisani")
navy,teal,gray="#172C46","#006D69","#455B72"
url="https://github.com/Tatu-pisani/fde-supportflow-ai/tree/pe2"
def line(x,y,t,z=10,f="Helvetica",c=navy):
    pdf.setFillColor(c)
    pdf.setFont(f,z)
    pdf.drawString(x,y,t)
def bar(y,h,c):
    pdf.setFillColor(c)
    pdf.rect(38,y,519,h,fill=1,stroke=0)
def head(n,t):
    bar(800,4,teal)
    line(39,778,"SUPPORTFLOW AI     /     FORWARD DEPLOYED ENGINEER     /     PE2",10,"Helvetica-Bold",teal)
    line(39,739,t,24,"Helvetica-Bold")
    line(39,716,"Tatiana Pisani     /     Motor LLM y validación estructurada     /     HU-01",11,"Helvetica",gray)
    line(39,34,url,10,"Helvetica-Bold",teal)
    pdf.linkURL(url,(38,30,420,48))
    line(511,34,f"0{n} / 02",10,"Helvetica-Bold",gray)
def section(y,t):
    line(39,y,t,14,"Helvetica-Bold",teal)
def para(y,t,z=10.5):
    for l in simpleSplit(t,"Helvetica",z,515):
        line(39,y,l,z)
        y-=z+4
    return y
def code(y,obj):
    t=json.dumps(obj,ensure_ascii=False)
    if len(t)>550 and "salida" in obj:
        obj["salida"]={k:v for k,v in obj["salida"].items() if k not in ("descripcion","ubicacion","equipo")}
        t=json.dumps(obj,ensure_ascii=False)
    print(t)
    lines=textwrap.wrap(t,99)
    bar(y-11*len(lines),11*len(lines)+17,"#E9F2F5")
    for l in lines:
        line(48,y,l,8.3,"Courier")
        y-=11
    return y
head(1,"Del correo a la propuesta de ticket")
para(683,"Como técnica de soporte quiero convertir un correo en una propuesta de ticket para reducir la carga manual. El responsable conserva la decisión de registrarla. El motor no modifica el ERP.")
section(626,"01    Contrato de datos")
y=600
for k,t in [
("Entrada","id_correo y solicitante_id exigen MSG- y USR- seguidos de 3 a 8 dígitos. El asunto admite de 1 a 160 caracteres y el mensaje de 5 a 4.000. Solo envío asunto y mensaje al modelo."),
("Salida","titulo de 3 a 100 caracteres, descripcion de 5 a 200, equipo y ubicacion literales o nulos. El estado distingue propuesta, ambiguo y fuera_de_alcance."),
("Clasificación","categoria admite Software, Hardware, Cableado o Impresora. prioridad acepta enteros de 0 a 5. Ambas quedan nulas si no hay propuesta. Una propuesta exige categoría y admite prioridad desconocida."),
("Revisión","confianza va de 0 a 1. faltantes enumera los datos pendientes. requiere_humano debe ser verdadero ante faltantes, confianza menor a 0,8 o un estado distinto de propuesta.")]:
    line(39,y,k,10.5,"Helvetica-Bold",teal)
    for l in simpleSplit(t,"Helvetica",10.3,426):
        line(130,y,l,10.3)
        y-=13
    y-=12
section(y-10,"02    Decisiones de diseño")
y-=34
for t in [
"Elegí GPT-OSS 20B de OpenAI vía la API de Groq por su cuota gratuita y su soporte de JSON estructurado. Compararía un modelo más caro con los mismos casos antes de cambiarlo. La confianza declarada sirve para derivar dudas y requiere calibración.",
"La plantilla src/prompt.txt trata el correo como dato, pide JSON y prohíbe inventar equipos o ubicaciones. P1 indica interrupción total, P2 un puesto bloqueado, P3 una alternativa y P4 trabajo programado. Si falta evidencia se conserva null para distinguirlo de P0.",
"Pydantic rechaza tipos incorrectos y campos extra. Si falla la validación, el motor registra el campo y el motivo y pide una corrección. Al segundo fallo devuelve un error estructurado y solicita revisión. Ante un límite inicial espera 65 s y reintenta una vez. Si persiste o falla la conexión, detiene el lote y registra el error."]:
    y=para(y,t)-9
section(y-7,"03    Repositorio y reproducción")
y=para(y-29,"Raíz   README.md, requirements.txt, .env.example sin clave, .gitignore, ejecutar.sh, consultas.json, casos.json, test_motor.py e informe.py. La carpeta src contiene motor.py y prompt.txt.")-5
para(y,"Con el entorno virtual activo, bash ejecutar.sh instala dependencias, prueba, mide y genera el PDF. La etiqueta pe2 identifica la entrega. Se excluyen .env, .venv y resultados/.",10)
pdf.showPage()
head(2,"Medición y evidencias")
para(685,"Cinco consultas personales reformuladas y anonimizadas como solicitudes de soporte. Las referencias se fijaron antes de la ejecución. Los casos 4 y 5 evalúan ambigüedad y alcance por separado.")
section(630,"01    Resultados por consulta")
def table(i,vals):
    y=595-i*25
    bar(y-8,25,navy if not i else ("#D9EFEB" if i==6 else ("#EFF4F7" if i%2 else "#F9FAFC")))
    for x,v in zip([45,183,241,299,400,497],vals):
        line(x,y,v,9.1,"Helvetica-Bold" if i in (0,6) else "Helvetica",navy if i else "#FFFFFF")
table(0,["Asunto","Validó","Acertó","Tokens E / S","USD est.","ms"])
for i,r in enumerate(rows,1):
    table(i,[r["asunto"][:26],"Sí" if r["salida"] else "No","Sí" if r["acierto"] else "No",f"{r['tokens_entrada']} / {r['tokens_salida']}",f"{float(r['costo_usd']):.9f}",f"{r['latencia_ms']:.1f}"])
a,b,c,d=[float(s["promedios"][k]) for k in ("tokens_entrada","tokens_salida","costo_usd","latencia_ms")]
table(6,["Promedio", "", "",f"{a:.1f} / {b:.1f}",f"{c:.9f}",f"{d:.1f}"])
para(417,"Groq Free sin cargo dentro de la cuota. USD estimados según usage de GPT-OSS 20B, incluidos reintentos. Por millón de tokens, USD 0,17 entrada, 0,09 en caché y 0,36 salida. Latencia con validación.",9.7)
pdf.linkURL("https://console.groq.com/docs/model/openai/gpt-oss-20b",(38,393,557,429))
n,m=s["exactos"],s["n_clasificables"]
section(366,"02    Comparación con la PE1")
y=para(344,f"Categoría y prioridad coincidieron en {n}/{m} propuestas de referencia ({100*n/m:.1f} %). La meta es al menos 95 % en 20 casos. Este resultado preliminar queda "+("por encima" if n/m>=.95 else "por debajo")+" del umbral. Todos los ejemplos clasificables son de Software. Las medias de costo y latencia no miden exactitud.")
section(y-13,"03    Salida de terminal | respuesta validada")
r=next(r for r in rows if r["salida"])
y=code(y-39,{k:r[k] for k in ("id","salida","intentos")})
section(y-23,"04    Salida de terminal | error controlado")
r=probar(respuesta(prioridad=6),respuesta(prioridad=6))
y=code(y-50,{k:r[k] for k in ("error","intentos","requiere_humano","validaciones")})
para(y-18,"El proveedor local de prueba devuelve prioridad 6 dos veces. El motor rechaza ambos intentos y deriva el caso. Esta prueba no integra las cinco mediciones de la API.",9.8)
pdf.save()
print(path)
