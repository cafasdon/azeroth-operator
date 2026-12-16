"""Local stdio tools over a fixed private saved-character source and pinned runtimes."""
import argparse
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import os
import stat
import threading
from jsonschema import validate as validate_schema

from tools import build_search as wire, gear_builds, talent_builds, level_gear, upgrade_finder
from tools.owned_build_optimizer import OwnedBuildOptimizer, bounded, STORAGE
from tools.owned_build_source import OwnedBuildSource, read_json
from tools.simulation_cache import SimulationCache, private_windows_path
from tools.sync_exports import absolute, ordinary

ERROR = 'Owned build tool unavailable, busy, changed or invalid'
LIST, PREPARE, EVALUATE = ('list_owned_build_characters', 'prepare_owned_build_search', 'evaluate_owned_build_window')
DESCRIPTION = ('Local saved captures only; no live character, current ownership, native legality or global optimum claim. '
               'Default selection is the configured saved export character; explicit name and realm override it. '
               'Without a model or explicit choice domains, optimise observed stats at levels 1-60. '
               'Stat points are not DPS. Native DPS requires level 60 and an explicit model. ')


def schemas():
    def obj(properties, required=()):
        return dict(type='object', properties=properties, required=list(required), additionalProperties=False)
    character = obj({k: dict(type='string', minLength=1, maxLength=256) for k in ('name', 'realm')}, ('name', 'realm'))
    shared = dict(character=dict(anyOf=[character, dict(type='null')]),
                  offset=dict(type='string', pattern='^(?:0|[1-9][0-9]{0,79})(?![\\s\\S])', default='0'),
                  limit=dict(type='integer', minimum=1, maximum=64, default=16))
    return {LIST: obj(dict(offset=dict(type='integer', minimum=0, maximum=1024, default=0),
                          limit=dict(type='integer', minimum=1, maximum=64, default=20))),
            PREPARE: obj(shared | dict(model=dict(anyOf=[dict(type='object'), dict(type='null')]),
                companion=upgrade_finder.options_schema(),
                stat_weights=dict(type='object', minProperties=1, maxProperties=32,
                    propertyNames=dict(pattern='^'+level_gear.TOKEN+'$', maxLength=96),
                    additionalProperties=dict(type='integer', minimum=1, maximum=10000),
                    description='Replace default stat weights. Use native tokens such as ITEM_MOD_AGILITY_SHORT.'),
                talent_weights=dict(type='object', minProperties=1, maxProperties=64,
                    propertyNames=dict(pattern='^[1-9][0-9]{0,9}$'),
                    additionalProperties=dict(type='integer', minimum=1, maximum=10000),
                    description='Points per additional rank by talent definition ID. Keep spent points.'),
                gear_choices=dict(anyOf=[gear_builds.schemas()['generate_gear_builds']['properties']['choices'], dict(type='null')]),
                talent_choices=dict(anyOf=[talent_builds.schemas()['generate_talent_builds']['properties']['choices'], dict(type='null')]))),
            EVALUATE: obj(shared | dict(expected_search_id=dict(type='string', pattern='^[0-9a-f]{64}(?![\\s\\S])')),
                          ('expected_search_id',))}


def age(captured_at):
    stamp = datetime.fromisoformat(captured_at.replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError(ERROR)
    return max(0, round((datetime.now(timezone.utc)-stamp).total_seconds()))


def output(report):
    report = deepcopy(report)
    if 'selection' in report:
        report['selection']['age_seconds'] = age(report['selection']['captured_at'])
    for row in report.get('characters', []):
        row['age_seconds'] = age(row['captured_at'])
    envelope = dict(content=[dict(type='text', text=wire.encoded(report))], isError=False)
    if len(wire.encoded(envelope).encode('ascii')) > wire.MAX_BYTES:
        raise ValueError(ERROR)
    return report


def validate(name, arguments):
    schema = schemas().get(name)
    if (schema is None or type(arguments) is not dict or not set(schema['required']) <= arguments.keys()
            or set(arguments)-schema['properties'].keys()):
        raise ValueError(ERROR)
    arguments = bounded(arguments)
    validate_schema(arguments, schema)
    return arguments


async def dispatch(name, arguments, optimizer):
    arguments = validate(name, arguments)
    if name == LIST:
        offset, limit = arguments.get('offset', 0), arguments.get('limit', 20)
        if type(offset) is not int or not 0 <= offset <= 1024:
            raise ValueError(ERROR)
        wire.integer(limit, 64)
        rows = optimizer.source.list_characters()['characters']
        if offset > len(rows):
            raise ValueError(ERROR)
        selected = []
        for row in rows[offset:offset+limit]:
            clean = {k: row[k] for k in ('character', 'client', 'snapshot_id', 'captured_at')}
            clean['storage'] = {scope: {k: row['storage'][scope][k] for k in ('observed', 'quantity', 'item_locations')
                                       if k in row['storage'][scope]} for scope in STORAGE}
            selected.append(clean)
        report = dict(characters=selected, character_count=len(rows), offset=offset,
                      next_offset=offset+limit if offset+limit < len(rows) else None,
                      live=False, active_character_verified=False, all_characters_covered=False)
    else:
        report = await (optimizer.prepare if name == PREPARE else optimizer.evaluate)(**arguments)
    return output(report)


def _private_path(path, directory=False):
    path = ordinary(path)
    info = path.stat()
    if (not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
            or not (private_windows_path(path) if os.name == 'nt' else
                    info.st_uid == os.getuid() and not info.st_mode & 0o077)):
        raise ValueError(ERROR)


def _check_source_acls(source, *, check_reader=False):
    _private_path(source.root, directory=True)
    _private_path(source.database)
    _private_path(source.database.parent, directory=True)
    if check_reader:
        _private_path(source.reader)
        _private_path(source.reader.parent, directory=True)


def _run_cancellable(coro_factory):
    """Run an async tool call on its own event loop with non-blocking thread-safe cancellation."""
    lock = threading.Lock()
    state = {'loop': None, 'task': None, 'cancelled': False}

    def runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            async def driver():
                with lock:
                    state['loop'] = loop
                    state['task'] = asyncio.current_task()
                    if state['cancelled']:
                        raise asyncio.CancelledError
                return await coro_factory()
            return loop.run_until_complete(driver())
        finally:
            with lock:
                state['loop'] = None
                state['task'] = None
            try:
                pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                for t in pending:
                    t.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.run_until_complete(loop.shutdown_default_executor())
            finally:
                asyncio.set_event_loop(None)
                loop.close()

    def cancel():
        with lock:
            state['cancelled'] = True
            loop = state['loop']
            task = state['task']
        if loop is not None and task is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass

    return runner, cancel


class ToolRunner:
    def __init__(self, optimizer, timeout=300):
        self.optimizer = optimizer
        self.timeout = timeout
        self.in_flight = False
        self._worker = None

    async def call(self, name, arguments):
        if self.in_flight:
            raise ValueError(ERROR)
        self.in_flight = True
        worker = None
        try:
            arguments = validate(name, arguments)
            _check_source_acls(
                self.optimizer.source,
                check_reader=getattr(self.optimizer.source, '_require_private_reader', False),
            )
            runner, cancel = _run_cancellable(lambda: dispatch(name, arguments, self.optimizer))
            worker = asyncio.create_task(asyncio.to_thread(runner))
            self._worker = worker
            def release(done):
                if self._worker is done:
                    self._worker = None
                    self.in_flight = False
                if not done.cancelled():
                    done.exception()
            worker.add_done_callback(release)
            try:
                async with asyncio.timeout(self.timeout):
                    result = await asyncio.shield(worker)
            except BaseException:
                cancel()
                terminate = getattr(self.optimizer.source, 'terminate_children', None)
                if callable(terminate):
                    terminate()
                try:
                    await asyncio.wait_for(asyncio.shield(worker), timeout=5)
                except BaseException:
                    pass
                raise
            return output(result)
        finally:
            if worker is None or (worker.done() and self._worker is worker):
                self._worker = None
                self.in_flight = False


def serve(optimizer, timeout=300):
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations
    server = Server('Azeroth Saved Owned Builds')
    tool_runner = ToolRunner(optimizer, timeout=timeout)
    @server.list_tools()
    async def list_tools():
        return [Tool(name=name, inputSchema=schema, description=DESCRIPTION + {
            LIST: 'List saved characters and captured storage counts, without historical or shared banks.',
            PREPARE: 'Set companion={} for a saved profile, upgrade finder and TomTom draft. Optional scenario compares main-hand swings. Use a separate model for native windows.',
            EVALUATE: 'Evaluate a remembered search window; repeat the same explicit selector if used at preparation.'}[name],
            annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
            for name, schema in schemas().items()]
    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        try:
            result = await tool_runner.call(name, arguments)
            return [TextContent(type='text', text=wire.encoded(result))]
        except Exception:
            return CallToolResult(isError=True, content=[TextContent(type='text', text=ERROR)])
    async def run():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())
    asyncio.run(run())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('serve',))
    for key in ('source', 'catalogue', 'probe', 'engine'):
        parser.add_argument('--'+key, required=True)
    parser.add_argument('--cache-root')
    args = parser.parse_args()
    try:
        path = ordinary(absolute(args.source))
        _private_path(path)
        source = OwnedBuildSource(read_json(path, 64*1024), require_private_reader=True)
        _check_source_acls(source, check_reader=True)
        cache = SimulationCache(ordinary(absolute(args.cache_root))) if args.cache_root else None
        serve(OwnedBuildOptimizer(source, args.catalogue, args.probe, args.engine, cache))
    except Exception:
        parser.exit(1, ERROR+'\n')


if __name__ == '__main__':
    main()
