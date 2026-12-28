"""TCP in front of the agent's unix socket, for debugging: only with SOUL_DOOR_TCP=HOST:PORT[,HOST:PORT...].

The unix socket stays the safe door, open to this user only. Over TCP, the first line of each connection must be the
token."""
import asyncio
import hmac


async def pump(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()        # a slow reader slows the sender, not our memory
    except OSError:
        pass
    finally:
        writer.close()


async def bridge(addresses, path, token):
    async def serve(reader, writer):
        try:
            line = await asyncio.wait_for(reader.readline(), 5)
            if not hmac.compare_digest(line.strip(), token.encode()):
                return writer.close()
            inner = await asyncio.open_unix_connection(path)
        except (OSError, ValueError, asyncio.TimeoutError):
            return writer.close()
        async with asyncio.TaskGroup() as both:
            both.create_task(pump(reader, inner[1]))
            both.create_task(pump(inner[0], writer))

    async def listen(address):
        host, _, port = address.rpartition(":")
        while True:
            try:
                server = await asyncio.start_server(serve, host.strip("[]"), int(port))
                break
            except OSError as e:        # a mesh address may come up later than we do
                print(f"bridge: {address}: {e}; trying again", flush=True)
                await asyncio.sleep(5)
        print(f"bridge: {address} -> {path}", flush=True)
        async with server:
            await server.serve_forever()

    async with asyncio.TaskGroup() as all_:
        for address in addresses.split(","):
            all_.create_task(listen(address))
