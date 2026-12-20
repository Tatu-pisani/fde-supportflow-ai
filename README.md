# SupportFlow AI | PE2
Tatiana Pisani · Forward Deployed Engineer. Convierte correos de soporte en propuestas de ticket sin escribir en el ERP.

## Reproducción desde un clon limpio (Git Bash, Windows, Python 3.12 o 3.13)
Desde la raíz del proyecto:
```bash
python -m venv .venv
source .venv/Scripts/activate
bash ejecutar.sh
```
En Linux o macOS activá con `source .venv/bin/activate`. El script instala dependencias, ejecuta las pruebas y pide la clave del plan Free de Groq (https://console.groq.com/keys) oculta si no está en GROQ_API_KEY ni en .env. También se puede copiar .env.example a .env y completar localmente. Nunca versionar claves.

## Ejecución por etapas
```bash
python -m pip install -r requirements.txt
python -m unittest -v test_motor
python test_motor.py
python src/motor.py
python informe.py
```
Los tests usan casos.json y un proveedor simulado, sin consumir saldo. El motor usa consultas.json y la API de Groq con openai/gpt-oss-20b, modelo de pesos abiertos de OpenAI. Se usa el SDK compatible de OpenAI apuntando a Groq. El proveedor es Groq. Elegí Free y no actives facturación.. Las cinco consultas son reformulaciones anónimas de situaciones personales, no tickets de un cliente. Los dos controles son ambiguo y fuera de alcance. Solo se envían asunto y mensaje. Las referencias se definen antes de medir. Los tres casos clasificables comparan estado, categoría y prioridad (incluida la abstención si falta información). Los controles también exigen revisión humana. Meta PE1 de 95 % en 20 casos, muestra preliminar de tres.

La plantilla está en src/prompt.txt. El contrato en src/motor.py valida JSON y pide una única corrección. Ante un límite inicial espera 65 segundos y reintenta una vez. Un fallo persistente de API interrumpe el lote y guarda parcial.json. Revisar cuota, modelo, conexión y clave según el error. Repetir el motor consume cuota y reemplaza mediciones.json al completar el lote. El PDF se regenera sin llamadas con python informe.py en resultados/FDE_PE2_Pisani_Tatiana.pdf. La terminal muestra un extracto de éxito y el error reproducible de prioridad 6. Se excluye el error local de las medias.
Tarifa estándar por millón de tokens (USD) 0.17 entrada, 0.09 caché y 0.36 salida. https://console.groq.com/docs/model/openai/gpt-oss-20b . Costo equivalente de referencia, sin cargo dentro de la cuota Free.
