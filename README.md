# auditoria-whatsapp

Lee la página de tiendas de un grupo de concesionarias y describe cómo atiende por WhatsApp.

Es el paso de verificación de la sección 2.2 de mi propuesta para el challenge de GTM Engineer de Atom. Antes de que la IA escriba la primera línea de un email, el dato tiene que estar en el sitio de la cuenta y quedar guardado con su URL y su fecha.

## Qué hace

1. Abre la página con un navegador (Playwright) y la recorre hasta el final para que cargue todo. Si la URL es la home, sigue hasta tres links internos de tiendas o unidades.
2. Con reglas fijas, sin IA, busca links a wa.me, api.whatsapp.com y web.whatsapp.com, teléfonos fijos y firmas de chats conocidos, como Atom, Blip, Huggy, Octadesk, RD Station o Zendesk.
3. Cuenta los números distintos y cuántos aparecen más de una vez.
4. Guarda un JSON por grupo con la URL, la fecha, el hash del HTML leído y una observación en una línea, lista para el campo `whatsapp_structure` de Attio.

Los números quedan guardados solo con el DDD y los últimos cuatro dígitos, porque la observación no necesita el número completo. El script respeta el `robots.txt` de cada sitio y no manda mensajes a nadie.

## Cómo correrlo

```
pip install -r requirements.txt
python -m playwright install chromium
python -m pytest -q
python audit.py accounts.csv
```

También corre en GitHub Actions, en el workflow `auditoria`, y deja los resultados en `results/`.

## Última corrida

Se completa con la primera corrida del workflow.

## Límites

- Cuenta lo que está en el HTML. Si un sitio muestra el número recién después de un clic, aparece como sin WhatsApp.
- Un número que se repite aparece en más de un link de la página. Puede atender a varias tiendas o estar en el encabezado y en una ficha a la vez, y por eso una persona revisa diez cuentas contra el sitio antes de cada lote.
