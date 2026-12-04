[
  {
    "pattern": "Chain of Responsibility",
    "function": "evaluate_ast",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It tries successive AST node type cases, with the matching evaluator handling the node, so dispatching through handlers fits its main branch structure."
  },
  {
    "pattern": "Chain of Responsibility",
    "function": "SafeSerializer.to_json_safe",
    "file": "src/smolagents/serialization.py",
    "reason": "It checks successive object types and uses the first matching serialization path, so type-specific handlers could remove most of its branches."
  },
  {
    "pattern": "Strategy",
    "function": "CodeAgent._step_stream",
    "file": "src/smolagents/agents.py",
    "reason": "It switches between streaming and non-streaming model output, making the output mode a natural choice between interchangeable strategies."
  },
  {
    "pattern": "Strategy",
    "function": "_parse_type_hint",
    "file": "src/smolagents/_function_type_hints_utils.py",
    "reason": "It selects schema conversion behavior by type-hint origin, so origin-specific strategies could replace the repeated conditional dispatch."
  },
  {
    "pattern": "Factory",
    "function": "Tool.validate_arguments",
    "file": "src/smolagents/tools.py",
    "reason": "It selects the accepted input type representation from configuration values and derives normalized input types, which could be delegated to type-specific constructors."
  },
  {
    "pattern": "Factory",
    "function": "DockerExecutor.__init__",
    "file": "src/smolagents/remote_executors.py",
    "reason": "It conditionally configures image creation and container startup from constructor settings, making setup selection a candidate for a configuration factory."
  },
  {
    "pattern": "Command",
    "function": "evaluate_import",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches on import node type and executes distinct import operations, which could be represented as commands with execution methods."
  },
  {
    "pattern": "Command",
    "function": "agglomerate_stream_deltas",
    "file": "src/smolagents/models.py",
    "reason": "It handles token usage, content, and tool-call delta actions in separate blocks, which could be encapsulated as commands that update the accumulated message."
  }
]