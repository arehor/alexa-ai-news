# Resumen semanal de IA para Alexa

Cada lunes un workflow de GitHub Actions lee fuentes RSS de IA, pide a Claude un resumen en español y publica `docs/feed.json`. Una skill Flash Briefing de Alexa lee ese feed y una rutina de Alexa lo reproduce a la hora que elijas.

## Archivos

- `generate_feed.py`: lee las fuentes, redacta el resumen y escribe `docs/feed.json` en el formato Flash Briefing (máx. 4.500 caracteres, texto plano).
- `sources.json`: fuentes RSS/Atom. Agrega o quita las que quieras.
- `.github/workflows/weekly-feed.yml`: se ejecuta los lunes a las 06:00 UTC (03:00 en Buenos Aires) y también a mano desde la pestaña Actions.

Sin `ANTHROPIC_API_KEY` el script funciona igual, pero solo lee titulares.

## Puesta en marcha

1. **Clave de Claude:** en el repo, *Settings > Secrets and variables > Actions > New repository secret*, con el nombre `ANTHROPIC_API_KEY`. La clave se crea en https://platform.claude.com.
2. **Publicar el feed:** *Settings > Pages*, Source "Deploy from a branch", rama `main`, carpeta `/docs`. La URL queda así: `https://<usuario>.github.io/alexa-ai-news/feed.json`.
3. **Primera ejecución:** *Actions > Resumen semanal de IA para Alexa > Run workflow*.
4. **Skill de Alexa:** en https://developer.amazon.com/alexa/console/ask, *Create Skill*, idioma Español (España, México o EE. UU., el mismo que tu Echo), modelo **Flash Briefing**, "Provision your own". Cuando pida el feed: contenido Texto, género Tecnología, frecuencia Semanal, URL del paso 2. No hace falta publicarla: queda en modo desarrollo y funciona en los dispositivos de tu cuenta.
5. **Activarla:** en la app de Alexa, *Más > Configuración > Noticias* (o *Resumen informativo*) y activa la skill.
6. **Una vez por semana:** en la app de Alexa, *Más > Rutinas > +*. Cuando: horario, lunes 08:00. Acción: *Noticias*. Elige tu Echo como dispositivo.

Para probar sin esperar a la rutina, di: "Alexa, ¿cuáles son las noticias?".

## Probar en local

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # opcional
python generate_feed.py
cat docs/feed.json
```
