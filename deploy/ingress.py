"""Relais TCP à destination fixe. Aucun décodage ni journalisation des requêtes."""

import asyncio


async def copy(reader, writer):
    while chunk := await asyncio.wait_for(reader.read(65536), 160):
        writer.write(chunk)
        await writer.drain()
    writer.write_eof()


async def connect(reader, writer):
    remote = None
    try:
        server, remote = await asyncio.wait_for(asyncio.open_connection("app", 8000), 5)
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(copy(reader, remote))
            tasks.create_task(copy(server, writer))
    except* (OSError, TimeoutError):
        pass
    finally:
        writer.close()
        if remote:
            remote.close()


async def main():
    server = await asyncio.start_server(connect, "0.0.0.0", 8080)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
