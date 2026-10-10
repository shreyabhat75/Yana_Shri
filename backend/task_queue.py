"""Background async task worker queue for heavy ML, audio analysis, and video processing."""
import uuid
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from database import db_create_task, db_update_task, db_get_task, db_list_tasks, db_get_task_stats

logger = logging.getLogger(__name__)

# Dedicated thread pool for async CPU/ML processing
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="task_worker")


def _run_task_wrapper(task_id, fn, args, kwargs):
    """Execute a task in background, tracking progress and updating SQLite state."""
    db_update_task(task_id, status="processing", progress=5)

    def progress_callback(percent):
        try:
            clamped = max(0, min(99, int(percent)))
            db_update_task(task_id, progress=clamped)
        except Exception:
            pass

    # Inject progress_callback if the target function accepts it
    call_kwargs = dict(kwargs)
    if "progress_callback" in fn.__code__.co_varnames:
        call_kwargs["progress_callback"] = progress_callback

    try:
        result = fn(*args, **call_kwargs)
        db_update_task(task_id, status="completed", progress=100, result=result)
    except Exception as exc:
        err_msg = str(exc) or "Unknown task execution error"
        logger.error(f"Task {task_id} failed: {traceback.format_exc()}")
        db_update_task(task_id, status="failed", progress=100, error=err_msg)


def enqueue_task(task_type: str, fn, *args, username: str = None, **kwargs) -> str:
    """Submit a function for asynchronous execution in the background queue.
    
    Returns the unique task_id.
    """
    task_id = uuid.uuid4().hex
    db_create_task(task_id, task_type=task_type, username=username)
    _executor.submit(_run_task_wrapper, task_id, fn, args, kwargs)
    return task_id


def get_task(task_id: str):
    """Retrieve task details from SQLite database."""
    return db_get_task(task_id)


def list_tasks(username: str = None, limit: int = 20):
    """List recent background tasks."""
    return db_list_tasks(username=username, limit=limit)


def get_task_stats():
    """Retrieve aggregate status counts for background tasks."""
    return db_get_task_stats()
