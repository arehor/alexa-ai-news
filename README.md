# Resumen semanal de IA para Alexa

Cada lunes un workflow de GitHub Actions ejecuta **Codex** ([openai/codex-action](https://github.com/openai/codex-action)). Codex busca en la web las noticias de IA de la última semana y escribe un guion en español. Después `build_feed.py` lo limpia y lo publica en `docs/feed.json`, en el formato Flash Briefing de Alexa. Una skill de Alexa lee ese feed y una rutina lo reproduce a la hora que elijas.

## Archivos

- `prompts/resumen-semanal.md`: las instrucciones para Codex. Edítalo para cambiar fuentes, tono o duración.
- `build_feed.py`: convierte el guion en texto plano, lo deja por debajo de 4.500 caracteres y escribe `docs/feed.json`. Si el guion sale vacío, no toca el feed.
- `.github/workflows/weekly-feed.yml`: se ejecuta los lunes a las 06:00 UTC (03:00 en Buenos Aires) y también a mano desde la pestaña Actions.

## Puesta en marcha

1. **Clave de OpenAI:** en *Settings > Secrets and variables > Actions > New repository secret*, crea `OPENAI_API_KEY`. La clave se saca de https://platform.openai.com/api-keys.
2. **Publicar el feed:** en *Settings > Pages*, elige "Deploy from a branch", rama `main` y carpeta `/docs`. El feed queda en `https://arehor.github.io/alexa-ai-news/feed.json`.
3. **Primera ejecución:** *Actions > Resumen semanal de IA para Alexa > Run workflow*.
4. **Skill de Alexa:** en https://developer.amazon.com/alexa/console/ask, *Create Skill* en el mismo español que tu Echo, con el modelo **Flash Briefing** y "Provision your own". En el feed: contenido Texto, género Tecnología, frecuencia Semanal y la URL del paso 2. No hace falta publicarla, porque en modo desarrollo funciona en los dispositivos de tu cuenta.
5. **Activarla:** en la app de Alexa, ve a *Más > Configuración > Noticias* y activa la skill.
6. **Una vez por semana:** en la app de Alexa, *Más > Rutinas > +*. Cuándo: lunes a las 08:00. Acción: *Noticias*.

Para probar sin esperar a la rutina, di: "Alexa, ¿cuáles son las noticias?".
