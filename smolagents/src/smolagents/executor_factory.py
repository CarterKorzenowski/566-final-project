from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .local_python_executor import LocalPythonExecutor, PythonExecutor
from .remote_executors import BlaxelExecutor, DockerExecutor, E2BExecutor, ModalExecutor


@dataclass(frozen=True)
class ExecutorSpec:
    builder: Callable[..., PythonExecutor]
    is_remote: bool


def _build_local(additional_authorized_imports, logger, max_print_outputs_length, executor_kwargs):
    return LocalPythonExecutor(
        additional_authorized_imports,
        **{"max_print_outputs_length": max_print_outputs_length} | executor_kwargs,
    )


def _remote(executor_class):
    def build(additional_authorized_imports, logger, max_print_outputs_length, executor_kwargs):
        return executor_class(additional_authorized_imports, logger, **executor_kwargs)

    return build


EXECUTOR_REGISTRY: dict[str, ExecutorSpec] = {
    "local": ExecutorSpec(_build_local, is_remote=False),
    "blaxel": ExecutorSpec(_remote(BlaxelExecutor), is_remote=True),
    "e2b": ExecutorSpec(_remote(E2BExecutor), is_remote=True),
    "docker": ExecutorSpec(_remote(DockerExecutor), is_remote=True),
    "modal": ExecutorSpec(_remote(ModalExecutor), is_remote=True),
}


def create_executor(
    executor_type: str,
    additional_authorized_imports: Any,
    logger: Any,
    max_print_outputs_length: Any,
    executor_kwargs: dict,
    has_managed_agents: bool,
) -> PythonExecutor:
    spec = EXECUTOR_REGISTRY.get(executor_type)
    if spec is None:
        raise ValueError(f"Unsupported executor type: {executor_type}")
    if spec.is_remote and has_managed_agents:
        raise Exception("Managed agents are not yet supported with remote code execution.")
    return spec.builder(additional_authorized_imports, logger, max_print_outputs_length, executor_kwargs)