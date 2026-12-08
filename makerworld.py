import re

import requests
from utilidades import nombre_color


def obtener_datos_makerworld(url):
    model_match = re.search(r"/models/(\d+)", url)

    if not model_match:
        raise ValueError("No pude encontrar el ID del modelo.")

    model_id = model_match.group(1)

    instance_match = re.search(r"profileId-(\d+)", url)
    instance_id = instance_match.group(1) if instance_match else None

    api_url = f"https://api.bambulab.com/v1/design-service/design/{model_id}"

    respuesta = requests.get(
        api_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=20
    )

    if respuesta.status_code != 200:
        raise ValueError(f"MakerWorld respondió con error {respuesta.status_code}")

    data = respuesta.json()
    design = data.get("design", data)

    nombre_modelo = design.get("title", "Modelo sin nombre")
    instances = design.get("instances", [])

    if not instances:
        raise ValueError("MakerWorld no entregó perfiles.")

    instancia = None

    if instance_id:
        for item in instances:
            if str(item.get("id")) == str(instance_id):
                instancia = item
                break

        if instancia is None:
            raise ValueError("Encontré el modelo, pero no el perfil indicado en el link.")
    else:
        for item in instances:
            if item.get("isDefault"):
                instancia = item
                break

        if instancia is None:
            instancia = instances[0]

    nombre_perfil = instancia.get("title", "Perfil sin nombre")
    segundos = int(instancia.get("prediction", 0) or 0)
    horas = segundos / 3600
    peso = float(instancia.get("weight", 0) or 0)

    filamentos = []

    for filamento in instancia.get("instanceFilaments", []):
        tipo = filamento.get("type", "Desconocido").upper()
        gramos = float(filamento.get("usedG", 0) or 0)
        codigo = str(filamento.get("color") or "").upper()
        color = nombre_color(codigo)

        filamentos.append({"Material": tipo, "Gramos": gramos, "Color": color})

    if not filamentos and peso > 0:
        filamentos.append({"Material": "DESCONOCIDO", "Gramos": peso, "Color": "SIN COLOR"})

    return {
        "modelo": nombre_modelo,
        "perfil": nombre_perfil,
        "horas": horas,
        "peso": peso,
        "filamentos": filamentos,
    }
