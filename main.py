from smolagents import CodeAgent, LiteLLMModel

def main():
    model = LiteLLMModel(
        model_id="ollama_chat/qwen2.5-coder:3b",
        api_base="http://localhost:11434",
    )

    # Create an agent with no tools
    agent = CodeAgent(tools=[], model=model)

    # Run the agent with a task
    result = agent.run("Calculate the sum of numbers from 1 to 10")
    print(result)



if __name__ == "__main__":
    main()