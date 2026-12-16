"""Only this directory is installed under ComfyUI/custom_nodes."""


async def comfy_entrypoint():
    from comfy_api.latest import ComfyExtension
    from .node import AriadneLocalPNG, AriadneLocalVideo

    class LocalExtension(ComfyExtension):
        async def get_node_list(self):
            return [AriadneLocalPNG, AriadneLocalVideo]

    return LocalExtension()
