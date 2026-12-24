# Network

- The host's browser runs `Sim` (`src/game/host.ts`) from a timer in a worker, because browsers put
  a hidden tab's own timers to sleep.
- Each player simulates only their own body (`src/game/me.ts`) and reports it 30 times a second. The
  host answers with a snapshot 30 times a second and with events as they happen.
- Two channels per guest: reports and snapshots go over one that may lose messages, acts and events
  over one that may not.
- Rooms move, so every report carries the house version (`v`). The host ignores positions from
  before the last shift.
- Memories, tools, the Lodger and all rolls of the dice belong to the host. Guests get the list of
  memories in `start`, so nothing random has to match between browsers.
- `Room` checks the shape of every message from a guest before it reaches the rules.

The public PeerJS broker introduces browsers to each other. It sees the room code and network
addresses, not names or play. Guests behind strict company or school networks may fail to connect,
since no relay server is configured (inference: not tested on such a network).
