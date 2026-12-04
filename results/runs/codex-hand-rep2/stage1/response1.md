[
  {
    "pattern": "Chain of Responsibility",
    "function": "SafeSerializer.from_json_safe",
    "file": "src/smolagents/serialization.py",
    "reason": "It tries a sequence of tagged type handlers and returns from the first matching type, so extracting those handlers could remove most of the dispatch branches."
  },
  {
    "pattern": "Chain of Responsibility",
    "function": "evaluate_call",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It resolves callable expressions through ordered AST-shape and name lookup cases, where the first match determines how the call is evaluated."
  },
  {
    "pattern": "Strategy",
    "function": "_parse_type_hint",
    "file": "src/smolagents/_function_type_hints_utils.py",
    "reason": "It selects among distinct schema-conversion algorithms based on the type hint origin, making each origin’s conversion a natural strategy."
  },
  {
    "pattern": "Strategy",
    "function": "get_clean_message_list",
    "file": "src/smolagents/models.py",
    "reason": "Its image and text handling switches on conversion flags, so strategies for those modes could isolate the repeated mode-dependent behavior."
  },
  {
    "pattern": "Factory",
    "function": "tool",
    "file": "src/smolagents/tools.py",
    "reason": "It constructs and configures a dynamic Tool subclass from a function’s schema, which is a class creation and configuration decision."
  },
  {
    "pattern": "Factory",
    "function": "DockerExecutor.__init__",
    "file": "src/smolagents/remote_executors.py",
    "reason": "It conditionally builds or reuses an image and configures container startup, which could be moved into focused creation helpers."
  }
]