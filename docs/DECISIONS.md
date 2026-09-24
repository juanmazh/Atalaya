# Decisiones técnicas

Las decisiones se añaden aquí con su fecha, fuente y motivo.

## 2026-09-24 — Límite del leaderboard de AoE2

La API de aoe2companion aceptó `per_page=100` y devolvió `perPage=100`; las peticiones `per_page=101`, `200` y `1000` respondieron HTTP 422. La fase 7 usará `PER_PAGE = 100`.

## 2026-09-24 — Forma de los eventos en directo de AoE2

El WebSocket entrega una lista de eventos y usa camelCase: `matchId`, `profileId`, `civName`, `colorHex` y `gameModeName`, entre otros. Los campos coinciden con los modelos previstos. El sondeo de 30 s produjo un único mensaje con ocho eventos `matchAdded`; ese mensaje real se conserva como fixture.

## 2026-09-24 — Variante del reproductor de YouTube

La variante A es la seleccionada: con el vídeo `n61ULEU7CO0` emitió `onReady` y pasó a `onStateChange 1`. El vídeo por defecto `jfKfPfyJRdk` devolvió error 150, ya contemplado como incrustación no permitida. La variante B no se necesita con esta estrategia; queda confirmar el audio manualmente.
