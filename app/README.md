# App

The Electron overlay: a transparent, always-on-top window with the character, microphone, speakers and approval cards.

## Layout

```
src/
  main/        main process: windows, IPC, starting Ollama and the backend
  renderer/    the overlay page
    audio/     playback with lip-sync, push-to-talk, wake listening
    avatar/    Live2D and the built-in robot avatar
    overlay.*  the full-screen layer for click rings and annotations
    net/       WebSocket connection
    ui/        status, subtitles, approval cards, HUD, window controls
    demo/      the scripted demo-recording mode
    util/      small DOM and encoding helpers
  shared/      message and state names (mirrors the backend)
scripts/       setup, login autostart and demo-video tools
test/
```

## Commands

| Command | Does |
|---|---|
| `npm start` | Run from `src/` |
| `npm run build` | Transpile with Babel into `build/` |
| `npm run start:build` | Build, then run the built copy |
| `npm test` | Unit tests |
| `npm run format` / `npm run format:check` | Prettier |
| `npm run fetch-live2d` | Download the Live2D Cubism Core (see its licence) |

The renderer uses ES modules and the main process uses CommonJS. Building is optional: `npm start` runs the source
directly.
