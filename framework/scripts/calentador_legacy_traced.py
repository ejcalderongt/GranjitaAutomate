from operator_traces import step, inspect_vision, VISION_PROMPT
from consumo_qa import buscar_y_consumir
import subprocess
import sys
import json
import time
import base64
import os
import requests
import telemetria_local
from datetime import datetime
import argparse
import random
from pathlib import Path
from struct import unpack
from tempfile import mkdtemp
from concurrent.futures import ThreadPoolExecutor, as_completed

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================
RUTA_ADB = r"C:\Program Files (x86)\panda_android\tools\adb.exe"
PUERTOS_ADB = ["5037", "5038"]
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
PROXY_APP_PACKAGE = "com.superproxy"
MAX_WORKERS = 3 # Hasta 3 placas simultáneas
COSTO_POR_EVALUACION = 0.0002

COMENTARIOS = [
    "Excelente video",
    "Muy bueno!",
    "Me encanta",
    "Increible",
    "Jajaja que bueno",
    "No puedo parar de verlo"
]

if __name__ == "__main__" and not OPENAI_API_KEY:
    print("ERROR: La variable de entorno OPENAI_API_KEY no esta configurada.")
    exit(1)

# ==========================================
# 1. FUNCIONES ADB
# ==========================================
def ejecutar_adb(puerto, args, timeout=10):
    comando = [RUTA_ADB, "-H", "127.0.0.1", "-P", puerto] + args
    result = subprocess.run(comando, capture_output=True, timeout=timeout)
    result.check_returncode()
    return result

def preparar_proxy_app(puerto, serial):
    print(f"  [{serial}] Abriendo Super Proxy...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "monkey", "-p", PROXY_APP_PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"])
    time.sleep(5)

def obtener_placas_conectadas():
    print("Buscando placas en los servidores de Panda...")
    placas = []
    vistos = set()
    for puerto in PUERTOS_ADB:
        try:
            proceso = ejecutar_adb(puerto, ["devices"], timeout=5)
            lineas = proceso.stdout.decode('utf-8', errors='ignore').strip().split('\n')[1:]
            for linea in lineas:
                if not linea.strip(): continue
                partes = linea.split()
                if len(partes) >= 2 and partes[1] == 'device' and partes[0] not in vistos:
                    vistos.add(partes[0])
                    placas.append({"serial": partes[0], "puerto": puerto})
                    print(f"  [OK] Puerto {puerto} - {partes[0]}")
        except Exception as e:
            print(f"  [ERROR] En puerto {puerto}: {e}")
    print(f"\nTotal: {len(placas)} placas conectadas.")
    return placas

@step('tiktok', 'captura', evidence='comando')
def capturar_pantalla(puerto, serial):
    proceso = ejecutar_adb(puerto, ["-s", serial, "exec-out", "screencap", "-p"])
    if not proceso.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Captura no es PNG valido")
    return proceso.stdout

@step('tiktok', 'apertura', evidence='comando')
def abrir_tiktok(puerto, serial):
    print(f"  [{serial}] Abriendo TikTok...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "am", "start", "-n", "com.zhiliaoapp.musically/com.ss.android.ugc.aweme.splash.SplashActivity"])
    time.sleep(6)

@step('tiktok', 'like', evidence='comando')
def hacer_like(puerto, serial):
    print(f"  [{serial}] Dando like...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "tap", "540", "1200"])
    time.sleep(0.1)
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "tap", "540", "1200"])
    time.sleep(1)

@step('tiktok', 'comentario', evidence='comando')
def hacer_comentario(puerto, serial, texto=None):
    def adb_input(*args):
        resultado = ejecutar_adb(puerto, ["-s", serial, "shell", "input", *args])
        if resultado.returncode:
            detalle = (resultado.stderr or b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"ADB {args[0]} devolvio {resultado.returncode}: {detalle}")

    cierre_pendiente = False
    try:
        captura = capturar_pantalla(puerto, serial)
        ancho, alto = unpack(">II", captura[16:24])
        if (ancho, alto) != (1080, 2280):
            print(f"  [{serial}] ADVERTENCIA: Resolucion {ancho}x{alto}. Coordenadas calibradas para 1080x2280.")

        raiz = Path(__file__).resolve().parent / "logs" / "diagnostico_comentarios"
        raiz.mkdir(parents=True, exist_ok=True)
        carpeta = Path(mkdtemp(prefix="comentario_", dir=raiz))

        cierre_pendiente = True
        adb_input("tap", "1020", "1500")
        time.sleep(2)
        (carpeta / "02_panel_abierto.png").write_bytes(capturar_pantalla(puerto, serial))

        adb_input("tap", "330", "2075")
        time.sleep(1.5)

        texto = texto if texto is not None else random.choice(COMENTARIOS)
        adb_input("text", texto.replace(" ", "%s"))
        time.sleep(1)
        (carpeta / "04_texto_escrito.png").write_bytes(capturar_pantalla(puerto, serial))

        adb_input("tap", "980", "1225")
        time.sleep(2)
        (carpeta / "05_despues_de_enviar.png").write_bytes(capturar_pantalla(puerto, serial))
        print(f"  [{serial}] Comentario enviado: '{texto}'")

    except Exception:
        raise RuntimeError("COMMENT_INPUT_FAILED") from None
    finally:
        if cierre_pendiente:
            try:
                adb_input("keyevent", "4")
                time.sleep(0.5)
            except Exception: pass

@step('tiktok', 'scroll', evidence='comando')
def hacer_scroll(puerto, serial):
    print(f"  [{serial}] Ejecutando scroll...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "swipe", "500", "1500", "500", "500", "300"])
    time.sleep(1)

# ==========================================
# 2. VISION
# ==========================================
@step('tiktok', 'vision', serial_index=None, success=False)
def evaluar_con_vision(imagen_bytes: bytes) -> str:
    started = time.monotonic()
    print("  Enviando captura a Vision...")
    b64_img = base64.b64encode(imagen_bytes).decode("utf-8")
    prompt = VISION_PROMPT
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_img}"}}
    ]}], "response_format": {"type": "json_object"}, "max_tokens": 180}
    try:
        r = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=15)
    except requests.RequestException:
        raise RuntimeError("VISION_NETWORK: no se obtuvo respuesta; lectura no comprobada") from None
    if not 200 <= r.status_code < 300:
        # Never log response bodies, request headers, keys or image payloads.
        try:
            body = r.json()
            error = body.get("error", {}) if isinstance(body, dict) else {}
            code = error.get("code") if isinstance(error, dict) else None
        except ValueError:
            code = None
        hints = {
            "expired_secret_key": "clave vencida; actualizar configuracion privada y reiniciar backend",
            "invalid_api_key": "credencial invalida; revisar configuracion privada",
            "insufficient_quota": "cuota API insuficiente; revisar facturacion API",
            "rate_limit_exceeded": "limite temporal de API; detener y revisar antes de reintentar",
            "model_not_found": "modelo no disponible para el proyecto",
        }
        reason = hints.get(code, "fallo de API; lectura no comprobada")
        raise RuntimeError(f"VISION_HTTP_{r.status_code}: {reason}") from None
    try:
        data = r.json()
        choices = data["choices"]
        if not isinstance(choices, list) or not choices:
            raise ValueError()
        choice = choices[0]
        if choice.get("finish_reason") != "stop":
            raise ValueError()
        message = choice["message"]
        if message.get("refusal"):
            raise ValueError()
        text = message["content"]
        ready = inspect_vision(text, 'tiktok', elapsed_ms=int((time.monotonic()-started)*1000))
        return 'PASS' if ready else 'BLOQUEO'
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise RuntimeError("VISION_RESPONSE_INVALID: lectura no comprobada; no es bloqueo detectado") from None



# ==========================================
# 3. LÓGICA DE PROCESAMIENTO POR PLACA
# ==========================================
@step('tiktok', 'ciclo', evidence='sin_confirmar')
def procesar_placa(puerto, serial, videos_por_placa):
    from core.interaction_capture import audit_attempt
    from core.operator_limits import DATA, DailyLimitReached, verificar_limites_diarios
    from operator_traces import CONTEXT
    run_id = (CONTEXT.get() or {}).get('run_id')
    stats = {"serial": serial, "exitos": 0, "bloqueos": 0, "errores": 0, "scrolls": 0, "likes": 0, "comentarios": 0, "costo": 0.0}

    print(f"\n--- [INICIO] Placa {serial} ({videos_por_placa} videos) ---")
    daily_telemetry = DATA / 'estado_placas.json'
    if not verificar_limites_diarios(serial, 'tiktok', telemetry=daily_telemetry):
        stats['estado'] = 'LIMITE_DIARIO'
        print(f'[{serial}] LIMITE_DIARIO: placa omitida.', flush=True)
        return stats
    preparar_proxy_app(puerto, serial)
    abrir_tiktok(puerto, serial)

    for j in range(videos_por_placa):
        print(f"  [{serial}] Video {j+1}/{videos_por_placa}")
        try:
            captura = capturar_pantalla(puerto, serial)
            veredicto = evaluar_con_vision(captura)
            stats["costo"] += COSTO_POR_EVALUACION
        except Exception as e:
            print(f"  [{serial}] Error tecnico de captura/vision: {e}")
            stats["errores"] += 1
            break

        if veredicto == "BLOQUEO":
            print(f"  [{serial}] Vision detectó BLOQUEO. Freno.")
            stats["bloqueos"] += 1
            try: telemetria_local.registrar_evento(serial, "FRENO_BLOQUEO", "BLOQUEO", False, costo_estimado_usd=COSTO_POR_EVALUACION)
            except Exception: pass
            break

        stats["exitos"] += 1
        dio_like = random.random() < 0.8
        comento = random.random() < 0.5

        try:
            if dio_like:
                with audit_attempt('tiktok', serial, 'like', lambda: capturar_pantalla(puerto, serial), run_id=run_id, limits_telemetry=daily_telemetry):
                    hacer_like(puerto, serial)
                stats["likes"] += 1
            if comento:
                texto = random.choice(COMENTARIOS)
                with audit_attempt('tiktok', serial, 'comment', lambda: capturar_pantalla(puerto, serial),
                                   comment=texto, run_id=run_id, limits_telemetry=daily_telemetry):
                    hacer_comentario(puerto, serial, texto)
                stats["comentarios"] += 1

            if not verificar_limites_diarios(serial, 'tiktok', telemetry=daily_telemetry):
                raise DailyLimitReached('LIMITE_DIARIO')
        except DailyLimitReached:
            stats['estado'] = 'LIMITE_DIARIO'
            print(f'[{serial}] LIMITE_DIARIO: placa detenida.', flush=True)
            break

        try:
            if dio_like and comento: telemetria_local.registrar_evento(serial, "PASS_LIKE_COMMENT_SCROLL", "PASS", True, costo_estimado_usd=COSTO_POR_EVALUACION)
            elif comento: telemetria_local.registrar_evento(serial, "PASS_COMMENT_SCROLL", "PASS", True, costo_estimado_usd=COSTO_POR_EVALUACION)
            elif dio_like: telemetria_local.registrar_evento(serial, "PASS_LIKE_SCROLL", "PASS", True, costo_estimado_usd=COSTO_POR_EVALUACION)
            else: telemetria_local.registrar_evento(serial, "PASS_SCROLL", "PASS", True, costo_estimado_usd=COSTO_POR_EVALUACION)
        except Exception as e: print(f"  Advertencia telemetria: {e}")

        hacer_scroll(puerto, serial)
        stats["scrolls"] += 1

    print(f"--- [FIN] Placa {serial} ---")
    return stats

# ==========================================
# 4. GESTIÓN DE LA TANDA Y REPORTE
# ==========================================
def ejecutar_tanda(placas: list, videos_por_placa):
    total = len(placas)
    print(f"\n=== INICIANDO TANDA DE {total} PLACAS x {videos_por_placa} VIDEOS ===")

    resultados = []
    # Usamos ThreadPoolExecutor para procesar en paralelo (máximo 3 a la vez)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futuros = {executor.submit(procesar_placa, p['puerto'], p['serial'], videos_por_placa): p for p in placas}

        for futuro in as_completed(futuros):
            try:
                res = futuro.result()
                resultados.append(res)
            except Exception as e:
                print(f"Error en hilo de placa: {e}")

    # Generar reporte JSON
    reporte = {
        "fecha": datetime.now().isoformat(),
        "total_placas": total,
        "videos_por_placa": videos_por_placa,
        "resumen": {
            "exitos": sum(r["exitos"] for r in resultados),
            "bloqueos": sum(r["bloqueos"] for r in resultados),
            "errores": sum(r["errores"] for r in resultados),
            "scrolls": sum(r["scrolls"] for r in resultados),
            "likes": sum(r["likes"] for r in resultados),
            "comentarios": sum(r["comentarios"] for r in resultados),
            "costo_estimado": sum(r["costo"] for r in resultados)
        },
        "detalle_placas": resultados
    }

    os.makedirs('reports', exist_ok=True)
    reporte_path = f"reports/tanda_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(reporte_path, 'w', encoding='utf-8') as f:
        json.dump(reporte, f, indent=4)

    print(f"\n=== FIN DE TANDA ===")
    print(f"Reporte guardado en: {reporte_path}")

# ==========================================
# 5. PRUEBA DIRIGIDA Y ARGUMENTOS
# ==========================================
def prueba_dirigida(placas_vivas, serial_predefinido=None, videos_por_placa=5):
    serial_target = serial_predefinido or input("Serial de la placa: ").strip()
    placa = next((p for p in placas_vivas if p["serial"] == serial_target), None)
    if not placa:
        print('DESCONECTADA: placa dirigida no disponible en ADB.', flush=True)
        raise SystemExit(2)

    os.makedirs('logs', exist_ok=True)
    with open(f"logs/prueba_{serial_target.replace(':', '_')}.log", 'w') as log:
        res = procesar_placa(placa["puerto"], serial_target, videos_por_placa)
        log.write(json.dumps(res, indent=2))
    if res.get("errores", 0):
        print("Prueba detenida por error tecnico; revisar captura/vision.")
        raise SystemExit(2)
    print(f"Prueba completada. Log: logs/prueba_{serial_target.replace(':', '_')}.log")

if __name__ == "__main__":
    sys.path.append(r'C:\dev\Framwork\framework')
    parser = argparse.ArgumentParser(description="Calentador TikTok")
    parser.add_argument("--serial", type=str, help="Serial para prueba dirigida", default=None)
    parser.add_argument("--limite", type=int, help="Limite de placas", default=None)
    parser.add_argument("--videos", type=int, help="Cantidad de videos por placa (default 5)", default=5)
    args = parser.parse_args()

    placas_vivas = obtener_placas_conectadas()

    if len(placas_vivas) > 0:
        if args.serial:
            prueba_dirigida(placas_vivas, serial_predefinido=args.serial, videos_por_placa=args.videos)
        elif args.limite:
            ejecutar_tanda(placas_vivas[:args.limite], args.videos)
        else:
            print(f"\nCantidad de videos por placa (default {args.videos}):")
            v_input = input("> ")
            videos = int(v_input) if v_input.isdigit() else args.videos
            print("\nOpciones:\n  1. Tanda normal\n  2. Prueba dirigida")
            opcion = input("Elige (1/2): ").strip()
            if opcion == "2": prueba_dirigida(placas_vivas, videos_por_placa=videos)
            else:
                cantidad = input(f"¿Cuántas placas? (1-{len(placas_vivas)}): ")
                try: ejecutar_tanda(placas_vivas[:int(cantidad)], videos)
                except ValueError: print("Número inválido.")
        try:
            if hasattr(telemetria_local, 'generar_resumen'): telemetria_local.generar_resumen()
        except Exception: pass
    else: print("No hay placas. Revisa Panda.")
