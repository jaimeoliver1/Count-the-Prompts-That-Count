def vkey(v):  # "v1.10.0" -> (1,10,0)
    return tuple(int(x) for x in v.lstrip("v").split("."))
