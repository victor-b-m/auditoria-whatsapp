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

## Última corrida, 27 de diciembre de 2026

| Grupo | Links de WhatsApp | Números distintos | Repetidos | Chat | Plataforma | Observación |
|---|---:|---:|---:|---|---|---|
| [Grupo Saga](https://www.gruposaga.com.br/lojas) | 96 | 48 | 14 | - | DealerSpace | 48 números de WhatsApp distintos, 14 se repiten en más de un lugar; sin chat central detectado |
| [Grupo Parvi](https://www.parvi.com.br/empresas) | 0 | 0 | 0 | - | Autoforce | La página menciona WhatsApp, pero el número no está en el HTML; sin chat central detectado |
| [Grupo Viamar](https://www.grupoviamar.com.br/unidades) | 1 | 1 | 0 | - | Autoforce | Un solo número de WhatsApp para todo el sitio; sin chat central detectado |
| [Automob](https://automob.com.br/empresas-do-grupo/lojas/) | - | - | - | - | - | No se pudo leer, el sitio respondió 520 |
| [Grupo Lider](https://grupolider.com.br/concessionarias) | 0 | 0 | 0 | - | DealerSpace | Sin links de WhatsApp en la página; sin chat central detectado |
| [Grupo Primavia](https://www.grupoprimavia.com.br/concessionarias) | 2 | 2 | 0 | - | DealerSpace | 2 números de WhatsApp distintos; sin chat central detectado |
| [Grupo Carbel](https://grupocarbel.com.br/) | - | - | - | - | - | No se pudo leer, el sitio respondió 403 |
| [Grupo Jorlan](https://www.grupojorlan.com.br/) | 0 | 0 | 0 | - | - | Sin links de WhatsApp en la página; sin chat central detectado |

- Grupo Saga es el caso más claro. La página de tiendas tiene 48 números distintos, 14 aparecen en más de una ficha y no hay chat central. Coincide con lo que se ve a mano en el sitio.
- En Parvi, Lider y Jorlan el número no está en la página leída. Parvi menciona WhatsApp, así que el contacto probablemente sale de un botón o un formulario. En Lider cada marca tiene su propio sitio, y la próxima versión tiene que seguir esos links.
- Automob y Carbel rechazaron la lectura desde los servidores de GitHub. Esas dos cuentas pasan a revisión manual.

## Límites

- Cuenta lo que está en el HTML. Si un sitio muestra el número recién después de un clic, aparece como sin WhatsApp.
- Solo sigue links del mismo dominio. Los grupos que tienen un sitio por marca necesitan la lista de esos sitios en `accounts.csv`.
- Algunos sitios rechazan la lectura desde servidores. Esos quedan registrados con el código que devolvieron y se revisan a mano.
- Un número que se repite aparece en más de un link de la página. Puede atender a varias tiendas o estar en el encabezado y en una ficha a la vez, y por eso una persona revisa diez cuentas contra el sitio antes de cada lote.
