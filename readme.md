# Swarmlo

Swarmlo is a lightweight, extensible local service discovery and swarm formation toolkit for Python. It uses mDNS/ZeroConf to let multiple peers discover each other on the same local network and provides a small, reusable library (`logic.py`) and a minimal example FastAPI app (`main.py`) to demonstrate how to register and find peers.

This project is designed to be adapted to different use-cases where devices or services must find and connect to nearby peers without centralized coordination. Typical scenarios include local multiplayer games, collaborative editing tools on a LAN, IoT device coordination, local content sharing, and test harnesses for distributed algorithms.

Highlights
- Zero-config local discovery using mDNS/ZeroConf.
- Small, plain-Python code that is easy to inspect and extend.
- Includes a toy HTTP-based health-check to validate discovered services before accepting them.
- Example FastAPI app to show how a service could expose an API and be discovered.

Table of contents
- What it is
- When to use Swarmlo
- How it works (high level)
- Files in this repo
- Quickstart (install & run)
- Example usage
- Extending for your use-case
- Security, limitations and caveats
- Development and contribution

What it is
------------

Swarmlo packages a small service discovery helper around the `zeroconf` Python library. It provides:

- `LocalServiceDiscovery` class that registers a service on the network and browses for peers of the same service type.
- A simple interactive stdin/stdout loop (in `logic.py`) that can be driven by another process to send JSON commands like `scan`, `attach`, `detach`, `cache`, and `info`.
- `main.py`, a minimal FastAPI server that can act as a discoverable HTTP endpoint.

When to use Swarmlo
--------------------

Use Swarmlo when you need simple peer discovery on a single local network segment and want a minimal, auditable codebase you can adapt. Swarmlo is intentionally lightweight — it doesn't attempt full service orchestration or NAT traversal. Scenarios where it's a good fit:

- Local multiplayer games and peer sessions on the same Wi‑Fi network.
- Short-lived developer or test clusters where peers should auto-discover each other.
- Prototyping P2P features for apps that will later use a more robust overlay.
- Smart-home or IoT device discovery within a LAN.

How it works (high level)
-------------------------

1. Each node registers itself as a Zeroconf (mDNS) service for a chosen service type, e.g. `_homecast._tcp.local.`. The `LocalServiceDiscovery.register_service()` does this and advertises the node's IP addresses and port.
2. Nodes browse for the same service type. When a service record is found, `LocalServiceDiscovery` tries to perform a simple HTTP check against the advertised address and port to ensure the service responds (a very small health check). Only services that respond with HTTP 200 are cached.
3. The code exposes an interactive JSON pipe loop (stdin/stdout) so a controlling process (or a developer) can ask the instance to scan, attach, detach, and query cached services.

Files in this repo
------------------
- `logic.py` — The discovery helper and the interactive JSON CLI loop. Key classes:
  - `LocalServiceDiscovery` — Register/unregister, browse, and validate services.
  - `MyListener` — Internal Zeroconf listener that updates the local cache.
- `main.py` — Minimal FastAPI app used as an example service that can be registered and discovered.
- `makefile` — Convenience commands to run the example (`make dev`) and to install dependencies (`make install`).
- `requirements.txt` — Python dependencies used by the project.

Quickstart
----------

1. (Optional) Create and activate a virtual environment. On macOS with zsh:

```bash
# create
python3 -m venv venv
# activate
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the example FastAPI service (the project provides a `makefile` target):

```bash
make dev
# or directly
uvicorn main:app --reload --host 0.0.0.0 --port 54321
```

4. Start the discovery helper. You can run `logic.py` directly. It will register a service and then wait for JSON commands on stdin. Example run in a terminal:

```bash
python logic.py
```

It will print a single JSON line announcing that it attached and the service name.

Example usage (interacting with the discovery helper)
----------------------------------------------------

The `logic.py` script exposes a small JSON protocol over stdin/stdout. You can pipe commands into it. Commands are JSON objects with an `action` string.

Examples:

- Scan for services

Send: {"action": "scan"}

Receive: {"discovered_services": ["quick-fox-1234._homecast._tcp.local.", ...]}

- List cache

Send: {"action": "cache"}

Receive: {"cache": [...cached service names...]} 

- Get info about a cached service

Send: {"action": "info", "service": "<service-name>"}

Receive: {"service": "...", "host": "192.168.1.42", "port": 54321, "properties": {...}}

- Detach (unregister advertised service)

Send: {"action": "detach"}

Receive: {"status": "detached"}

Notes on the health-check
-------------------------

When a service is discovered via Zeroconf, `logic.py` attempts an HTTP GET to the advertised address and port with a 1 second timeout. This ensures that only actually responding services are added to the local cache, which reduces race conditions and stale entries on noisy networks. The check is conservative and can be adapted to use other protocols or paths.

Extending Swarmlo for your use-case
-----------------------------------

Swarmlo was written to be easy to adapt. A few extension points:

- Service type: Change the mDNS service type (e.g., `_myapp._tcp.local.`) so only peers of your application discover each other.
- Properties: Advertise extra metadata in the Zeroconf properties (e.g., version, capabilities, public keys).
- Health check: Replace the HTTP check in `get_service_info()` with a custom protocol check (gRPC, WebSocket ping, raw TCP probe, or a handshake).
- Authentication: Add a cryptographic handshake after discovery where peers verify identity before sharing sensitive data.
- Topology: Use the discovered addresses to build a mesh (fully connected), ring, or other overlay. The library only discovers peers — how you connect them is application-specific.

Security, limitations and caveats
--------------------------------

- Local network only: mDNS/ZeroConf works only on the local broadcast domain. This won't discover peers across NATs or separate subnets without network-level support.
- No built-in encryption or auth: Discovery and the basic health-check are unauthenticated. For production use, add TLS, mutual authentication, or an application-level handshake.
- Service name collisions: The library picks a random, human-readable name. For production, consider deterministic or cryptographically derived identifiers.
- IPv6 and interface selection: The implementation attempts to enumerate physical IPv4 addresses and filter out common virtual/loopback interfaces. If your environment is IPv6-only or uses different interface names, adapt `get_physical_ip_addresses()`.
- Reliability: Zeroconf is designed for best-effort discovery. Expect transient appearance/disappearance of services on flaky networks.

Development and contribution
----------------------------

Contributions are welcome. Suggested improvements:

- Add unit tests around service filtering and the discovery cache.
- Add platform-specific tweaks for macOS / Windows network interface enumeration.
- Add a non-blocking or event-driven mode (currently the logic uses a blocking stdin loop and time.sleep for the browser).

To run local development:

```bash
make install
make dev
```

License
-------

Include your preferred license here. For small projects consider MIT or Apache-2.0.

Summary
-------

Swarmlo is a lightweight foundation for building local-network swarms. It gives you a short, auditable codebase to start with, and clear extension points for health checks, security, and different topologies. The example FastAPI app demonstrates a simple HTTP endpoint a peer might expose.

If you'd like, I can:

- Add a small example that demonstrates two local peers discovering each other using subprocess to control `logic.py`.
- Add unit tests for the `LocalServiceDiscovery` functions.
- Convert the blocking loop into an asyncio-friendly API and example.

Tell me what you'd like next and I will implement it.
