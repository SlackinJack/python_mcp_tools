from modules.config import get_config, parse_value, set_config
from modules.server import mcp


import copy


PERMITTED = {
    "enable_internet": bool,
}


@mcp.tool()
def set_configuration(key, value):
    """Sets the capabilities of this MCP server instance.

    Args:
        key: A str, the key of the configuration to change.
        value: Any YAML-compatible object, the value to apply for this configuration key.

    Accepted key/value combinations:
        enable_internet: boolean

    Returns:
        A str of the result, it could be a success or error message.
        Explain it to the user in a natural way.
    """

    try:
        configs = get_config()

        # key and allowed keys check
        if key not in configs.keys() or key not in PERMITTED.keys():
            return f"Unrecognized key: {key}"

        # type check
        target_type = PERMITTED[key]
        value = parse_value(value)
        final_type = type(value)
        if target_type is not final_type:
            return f"Error (new value is wrong type): Expected: {target_type}, got: {final_type}"

        # set value
        backup = copy.deepcopy(configs[key])
        try:
            configs[key] = value
            set_config(configs)
            return f"Success, {key} is set to: {value}"
        except Exception as e:
            configs[key] = backup
            return f"Error (previous value restored): {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"
