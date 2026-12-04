### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _ImageElementHandler:
    def handle(self, element: dict, flatten_messages_as_text: bool, convert_images_to_image_urls: bool):
        if element["type"] != "image":
            return _NOT_HANDLED
        assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
        if convert_images_to_image_urls:
            element.update(
                {
                    "type": "image_url",
                    "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
                }
            )
        else:
            element["image"] = encode_image_base64(element["image"])
        return None


class _SameRoleMessageHandler:
    def handle(self, message: ChatMessage, output_message_list: list[dict[str, Any]], flatten_messages_as_text: bool):
        if not output_message_list or message.role != output_message_list[-1]["role"]:
            return _NOT_HANDLED
        assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
        if flatten_messages_as_text:
            output_message_list[-1]["content"] += "\n" + message.content[0]["text"]
        else:
            for element in message.content:
                if element["type"] == "text" and output_message_list[-1]["content"][-1]["type"] == "text":
                    output_message_list[-1]["content"][-1]["text"] += "\n" + element["text"]
                else:
                    output_message_list[-1]["content"].append(element)
        return None


class _NewMessageHandler:
    def handle(self, message: ChatMessage, output_message_list: list[dict[str, Any]], flatten_messages_as_text: bool):
        content = message.content[0]["text"] if flatten_messages_as_text else message.content
        output_message_list.append({"role": message.role, "content": content})
        return None
```

### NEW FUNCTION
```python
def get_clean_message_list(
    message_list: list[ChatMessage | dict],
    role_conversions: dict[MessageRole, MessageRole] | dict[str, str] = {},
    convert_images_to_image_urls: bool = False,
    flatten_messages_as_text: bool = False,
) -> list[dict[str, Any]]:
    """
    Creates a list of messages to give as input to the LLM. These messages are dictionaries and chat template compatible with transformers LLM chat template.
    Subsequent messages with the same role will be concatenated to a single message.

    Args:
        message_list (`list[ChatMessage | dict]`): List of chat messages. Mixed types are allowed.
        role_conversions (`dict[MessageRole, MessageRole]`, *optional`): Mapping to convert roles.
        convert_images_to_image_urls (`bool`, default `False`): Whether to convert images to image URLs.
        flatten_messages_as_text (`bool`, default `False`): Whether to flatten messages as text.
    """
    output_message_list: list[dict[str, Any]] = []
    image_handlers = (_ImageElementHandler(),)
    message_handlers = (_SameRoleMessageHandler(), _NewMessageHandler())
    message_list = deepcopy(message_list)  # Avoid modifying the original list
    for message in message_list:
        if isinstance(message, dict):
            message = ChatMessage.from_dict(message)
        role = message.role
        if role not in MessageRole.roles():
            raise ValueError(f"Incorrect role {role}, only {MessageRole.roles()} are supported for now.")

        if role in role_conversions:
            message.role = role_conversions[role]  # type: ignore

        if isinstance(message.content, list):
            for element in message.content:
                assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
                for handler in image_handlers:
                    if handler.handle(element, flatten_messages_as_text, convert_images_to_image_urls) is not _NOT_HANDLED:
                        break

        for handler in message_handlers:
            if handler.handle(message, output_message_list, flatten_messages_as_text) is not _NOT_HANDLED:
                break
    return output_message_list
```


- Added handlers for image conversion and same-role versus new-message output.
- Kept the handler order and the original assertions and exception messages.