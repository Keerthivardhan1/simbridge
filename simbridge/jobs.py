"""Run a simulation in a separate process with a wall-clock deadline."""
import logging
import multiprocessing
import time

from simbridge.agent import AgentError, operation, run_experiment

log = logging.getLogger(__name__)


def _worker(connection, experiment, limits, include_trajectory):
    try:
        connection.send(run_experiment(experiment, limits=limits,
                                       include_trajectory=include_trajectory))
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        connection.close()


@operation
def run_isolated(experiment, *, limits=None, include_trajectory=False,
                 timeout=10, cancel_event=None):
    """Run a job in a spawned process. An optional threading event cancels it."""
    from simbridge.core.models import validate_number

    timeout = validate_number(timeout, "timeout", minimum=0.001, maximum=300)
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_worker, args=(sender, experiment, limits, include_trajectory))
    start = time.monotonic()
    try:
        process.start()
        sender.close()
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise AgentError("CANCELLED", "Simulation job was cancelled.")
            remaining = timeout - (time.monotonic()-start)
            if remaining <= 0:
                raise AgentError("TIME_LIMIT", "Simulation job exceeded its wall-clock deadline.")
            if receiver.poll(min(0.05, remaining)):
                try:
                    result = receiver.recv()
                except EOFError as exc:
                    raise AgentError("ENGINE_ERROR", "Simulation worker exited without a result.") from exc
                log.info("Simulation job finished", extra={"elapsed_seconds": time.monotonic()-start,
                                                           "job_ok": result.get("ok", False)})
                return result
            if not process.is_alive():
                raise AgentError("ENGINE_ERROR", "Simulation worker exited without a result.")
    finally:
        sender.close()
        receiver.close()
        if process.pid is not None:
            process.join(timeout=0.1)
            if process.is_alive():
                process.terminate()
                process.join()
            process.close()
