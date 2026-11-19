# Rudcon user guide

This guide grows with Rudcon: each step of the [plan](PLAN.md) adds the walk-through for what it built. The words in capitals, such as Idea, Core text and Channel, are defined in [CONTEXT.md](../CONTEXT.md).

## Starting and stopping Rudcon

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 (20.19 and newer also works). Rudcon needs no keys to start.

1. Open a terminal in the `rudcon` folder.
2. Run:

   ```
   uv run rudcon serve
   ```

   On the first start, and whenever the screens have changed, Rudcon builds its screens first. That takes about a minute the first time.
3. When it prints `Rudcon is running at http://127.0.0.1:8000`, open that address in your browser. It also prints where your data is kept and where its log is.

To stop Rudcon, press Ctrl+C in that terminal.

Rudcon only listens on this machine. Nobody else on your network can open it, and other websites cannot send it requests through your browser.

### Settings

Rudcon reads its settings from a file called `.env` in the `rudcon` folder. To create it, copy `.env.example` to `.env`; that file explains each setting. The OpenRouter key is needed from step 2 of the plan on. Nothing else needs setting.

### Where your data is kept

| What | Where |
|---|---|
| The database | `data/rudcon.db` |
| The log | `data/logs/rudcon.log`, at most four files of 1 MB each |

Neither goes into version control. The log never contains keys or tokens: Rudcon replaces them with `[redacted]` before writing.

### When something goes wrong

| Rudcon says | What happened, and what to do |
|---|---|
| Port 8000 is already in use | Rudcon, or another program, is already running on that port. Open http://127.0.0.1:8000 to check. To run a second Rudcon, start it with `uv run rudcon serve --port 8001`. |
| Rudcon's server is not answering | The terminal running Rudcon was closed, or Rudcon was stopped. Start it again, then press Try again on the screen. |
| Something went wrong inside Rudcon | A failure nobody foresaw. The message names the log file; the details are at its end. |
| This screen failed to show | A screen broke in the browser. Press Show the screen again. The error was also sent to Rudcon's log. |
| Rudcon will not listen on … | `RUDCON_HOST` in `.env` points beyond this machine. Remove that line. |
| Rudcon's screens need building, and that needs Node.js | Install Node.js 22, then start Rudcon again. |

## Finding your way

The sidebar is a map of the way content travels.

- **The line** runs from **Ideas** through the **Content Workshop** to the **Archive**: an Idea is written up as a Core text, made into Pieces, and kept once published.
- **The Channels** branch off the line, each in its own colour: Website green, X amber, YouTube violet, LinkedIn blue. A screen's title carries the same mark as its entry in the sidebar.
- **Below the line** are the screens that serve the whole pipeline: Models, Knowledge base and Settings.
- **Start page** at the top is the overview.

The switch at the bottom of the sidebar sets the colours: System follows your computer's light or dark setting, or choose Light or Dark. The choice is remembered in this browser.

On a narrow window, the sidebar folds away behind the Menu button.

A screen that is not built yet says what it will be for and which steps of the plan build it.
