from types import SimpleNamespace


def _patch_client(func, fake_client):
    func.__globals__["CLIENT"] = fake_client


def _build_fake_client(capture):
    class _Completions:
        def create(self, **kwargs):
            capture.update(kwargs)
            content = "Synthetic response for local execution."
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
            )

    class _Chat:
        completions = _Completions()

    class _Client:
        chat = _Chat()

    return _Client()


def test_generate_draft(generate_draft_fn):
    capture = {}
    _patch_client(generate_draft_fn, _build_fake_client(capture))

    topic = "The impact of AI on education"
    out = generate_draft_fn(topic)

    assert isinstance(out, str), "Output must be a string."
    assert capture.get("messages"), "Messages were not sent to the model."
    prompt = capture["messages"][0]["content"]
    assert topic in prompt, "Prompt must include the topic."
    print("test_generate_draft passed")


def test_reflect_on_draft(reflect_on_draft_fn):
    capture = {}
    _patch_client(reflect_on_draft_fn, _build_fake_client(capture))

    draft = "This is a sample draft essay with room for improvement."
    out = reflect_on_draft_fn(draft)

    assert isinstance(out, str), "Output must be a string."
    assert capture.get("messages"), "Messages were not sent to the model."
    prompt = capture["messages"][0]["content"]
    assert draft in prompt, "Prompt must include the original draft."
    print("test_reflect_on_draft passed")


def test_revise_draft(revise_draft_fn):
    capture = {}
    _patch_client(revise_draft_fn, _build_fake_client(capture))

    original = "Original draft text."
    reflection = "Please improve clarity and support the argument."
    out = revise_draft_fn(original, reflection)

    assert isinstance(out, str), "Output must be a string."
    assert capture.get("messages"), "Messages were not sent to the model."
    prompt = capture["messages"][0]["content"]
    assert original in prompt, "Prompt must include the original draft."
    assert reflection in prompt, "Prompt must include reflection feedback."
    print("test_revise_draft passed")
