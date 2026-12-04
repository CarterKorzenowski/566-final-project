[
  {
    "pattern": "Chain of Responsibility",
    "function": "SafeSerializer.from_json_safe",
    "file": "src/smolagents/serialization.py",
    "reason": "It tries a sequence of tagged-type handlers and returns from the first matching type, so separating those handlers could remove much of its branching."
  },
  {
    "pattern": "Chain of Responsibility",
    "function": "_parse_type_hint",
    "file": "src/smolagents/_function_type_hints_utils.py",
    "reason": "It checks type-hint origins in sequence and applies the first matching parser, making the branches natural independent handlers."
  },
  {
    "pattern": "Strategy",
    "function": "get_clean_message_list",
    "file": "src/smolagents/models.py",
    "reason": "Image encoding and message flattening behavior switches on the conversion settings, which can be handled by strategies selected from those options."
  },
  {
    "pattern": "Strategy",
    "function": "MultiStepAgent.run",
    "file": "src/smolagents/agents.py",
    "reason": "It selects streaming or non-streaming execution from the stream setting, so those execution paths can be represented as interchangeable strategies."
  },
  {
    "pattern": "Factory",
    "function": "tool",
    "file": "src/smolagents/tools.py",
    "reason": "It constructs and configures a dynamic Tool subclass from a function's schema, making the class creation a factory responsibility."
  },
  {
    "pattern": "Factory",
    "function": "DockerExecutor.__init__",
    "file": "src/smolagents/remote_executors.py",
    "reason": "It selects whether to reuse or build an image and configures container startup based on constructor options, which could be delegated to creation helpers."
  },
  {
    "pattern": "Command",
    "function": "evaluate_import",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches on AST import node type and executes distinct import actions that could be encapsulated as commands."
  },
  {
    "pattern": "Command",
    "function": "evaluate_class_def",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches class-body statements by AST node type and performs separate operations that could be encapsulated as commands."
  }
]