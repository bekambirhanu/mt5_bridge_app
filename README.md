# MT5 Bridge — Desktop Trade Executor

A cross-platform desktop app that bridges a remote trading server to a local MetaTrader 5 terminal via WebSocket.

## Project Structure

```
mt5_bridge/
├── main.py                  # App entry point, Flet UI shell
├── core/
│   ├── __init__.py
│   ├── socket_client.py     # WebSocket/SocketIO persistent client
│   ├── trade_executor.py    # MT5 integration + Mock Mode
│   ├── auth.py              # Keyring credential storage
│   └── logger.py            # Structured in-app log system
├── ui/
│   ├── __init__.py
│   ├── dashboard.py         # Main dashboard view
│   ├── settings.py          # Broker settings tab
│   └── components.py        # Reusable UI widgets
├── assets/
│   └── icon.png
├── requirements.txt
└── README.md
```

## Setup

```bash
pip install -r requirements.txt
python main.py
```

## Mock Mode
On Mac/Linux (where MetaTrader5 is unavailable), the app automatically enters **Mock Mode**.
Trade executions are simulated and clearly labelled in the log.

## Authentication
- Enter your **Device Link Key** on first launch.
- Broker credentials are stored securely in the OS keychain via `keyring`.
