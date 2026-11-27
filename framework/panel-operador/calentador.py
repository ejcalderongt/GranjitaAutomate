from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from uuid import uuid4
import subprocess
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

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================
RUTA_ADB = r"C:\Program Files (x86)\panda_android\tools\adb.exe"
PUERTOS_ADB = ["5037", "5038"]
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
PROXY_APP_PACKAGE = "com.superproxy"

COMENTARIOS = [
    "Excelente video",
    "Muy bueno!",
    "Me encanta",
    "Increible",
    "Jajaja que bueno",
    "No puedo parar de verlo"
]

if not OPENAI_API_KEY:
    print("ERROR: La variable de entorno OPENAI_API_KEY no esta configurada.")
    exit(1)

# ==========================================
# 1. FUNCIONES ADB
# ==========================================
def ejecutar_adb(puerto, args, timeout=10):
    comando = [RUTA_ADB, "-H", "127.0.0.1", "-P", puerto] + args
    return subprocess.run(comando, capture_output=True, timeout=timeout)

def preparar_proxy_app(puerto, serial):
    print(f"  [{serial}] Abriendo Super Proxy...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "monkey", "-p", PROXY_APP_PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"])
    time.sleep(5)

def obtener_placas_conectadas():
    print("Buscando placas en los servidores de Panda...")
    placas = []
    for puerto in PUERTOS_ADB:
        try:
            proceso = ejecutar_adb(puerto, ["devices"], timeout=5)
            lineas = proceso.stdout.decode('utf-8', errors='ignore').strip().split('\n')[1:]
            for linea in lineas:
                if not linea.strip(): continue
                partes = linea.split()
                if len(partes) >= 2 and partes[1] == 'device':
                    placas.append({"serial": partes[0], "puerto": puerto})
                    print(f"  [OK] Puerto {puerto} - {partes[0]}")
        except Exception as e:
            print(f"  [ERROR] En puerto {puerto}: {e}")
    print(f"\nTotal: {len(placas)} placas conectadas.")
    return placas

def capturar_pantalla(puerto, serial):
    proceso = ejecutar_adb(puerto, ["-s", serial, "exec-out", "screencap", "-p"])
    if not proceso.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Captura no es PNG valido")
    return proceso.stdout

def abrir_tiktok(puerto, serial):
    print(f"  [{serial}] Abriendo TikTok...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "am", "start", "-n", "com.zhiliaoapp.musically/com.ss.android.ugc.aweme.splash.SplashActivity"])
    time.sleep(6)

def hacer_like(puerto, serial):
    print(f"  [{serial}] Dando like...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "tap", "540", "1200"])
    time.sleep(0.1)
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "tap", "540", "1200"])
    time.sleep(1)

def hacer_comentario(puerto, serial):
    def adb_input(*args):
        resultado = ejecutar_adb(puerto, ["-s", serial, "shell", "input", *args])
        if resultado.returncode:
            detalle = (resultado.stderr or b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"ADB {args[0]} devolvio {resultado.returncode}: {detalle}")

    cierre_pendiente = False
    try:
        # Validar resolucion para asegurar coordenadas
        captura = capturar_pantalla(puerto, serial)
        ancho, alto = unpack(">II", captura[16:24])
        if (ancho, alto) != (1080, 2280):
            print(f"  [{serial}] ADVERTENCIA: Resolucion {ancho}x{alto}. Las coordenadas estan calibradas para 1080x2280.")

        # Crear carpeta de diagnostico
        raiz = Path(__file__).resolve().parent / "logs" / "diagnostico_comentarios"
        raiz.mkdir(parents=True, exist_ok=True)
        carpeta = Path(mkdtemp(prefix="comentario_", dir=raiz))
        print(f"  [{serial}] [DIAGNOSTICO] Capturas en: {carpeta}")

        cierre_pendiente = True

        # 1. Abrir comentarios
        print(f"  [{serial}] Abriendo panel de comentarios (1020, 1500)...")
        adb_input("tap", "1020", "1500")
        time.sleep(2)
        (carpeta / "02_panel_abierto.png").write_bytes(capturar_pantalla(puerto, serial))

        # 2. Enfocar campo de texto
        print(f"  [{serial}] Enfocando campo de texto (330, 2075)...")
        adb_input("tap", "330", "2075")
        time.sleep(1.5)

        # 3. Escribir texto
        texto = random.choice(COMENTARIOS)
        print(f"  [{serial}] Escribiendo: '{texto}'...")
        adb_input("text", texto.replace(" ", "%s"))
        time.sleep(1)
        (carpeta / "04_texto_escrito.png").write_bytes(capturar_pantalla(puerto, serial))

        # 4. Enviar (Boton Post)
        print(f"  [{serial}] Intentando enviar (980, 1225)...")
        adb_input("tap", "980", "1225")
        time.sleep(2)
        (carpeta / "05_despues_de_enviar.png").write_bytes(capturar_pantalla(puerto, serial))
        print(f"  [{serial}] [DIAGNOSTICO] Toque de envio ejecutado. Revisa si el texto aparece en la lista.")

    except Exception as e:
        print(f"  [{serial}] [DIAGNOSTICO] ERROR en comentario: {e}")
    finally:
        if cierre_pendiente:
            try:
                adb_input("keyevent", "4")
                time.sleep(0.5)
            except Exception as e:
                print(f"  [{serial}] [DIAGNOSTICO] ERROR al cerrar: {e}")

def hacer_scroll(puerto, serial):
    print(f"  [{serial}] Ejecutando scroll...")
    ejecutar_adb(puerto, ["-s", serial, "shell", "input", "swipe", "500", "1500", "500", "500", "300"]).check_returncode()
    time.sleep(1)

# ==========================================
# 2. VISION
# ==========================================
def evaluar_con_vision(imagen_bytes: bytes) -> str:
    print("  Enviando captura a Vision...")
    b64_img = base64.b64encode(imagen_bytes).decode('utf-8')
    prompt = "Eres un inspector. Responde SOLO con 'PASS' si ves el feed de TikTok normal, o 'BLOQUEO' si ves captcha, login o pantalla de error."
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}}
        ]}],
        "max_tokens": 10
    }
    try:
        r = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=15)
        respuesta = r.json()['choices'][0]['message']['content'].strip().upper()
        return "PASS" if "PASS" in respuesta else "BLOQUEO"
    except Exception as e:
        print(f"  Error en Vision: {e}")
        return "BLOQUEO"

# ==========================================
# 3. LÓGICA DE CALENTAMIENTO (CON BUCLE)
# ==========================================
def procesar_placa(puerto, serial, videos_por_placa, log_file=None):
    resultado = dict(estado="error", likes_intentados=0, comentarios_intentados=0,
                     scrolls=0, bloqueos=0, evaluaciones_vision=0)
    def log(msg):
        print(msg)
        if log_file:
            log_file.write(msg + "\n")

    log(f"\n--- Procesando placa {serial} ({videos_por_placa} videos) ---")
    try:
        preparar_proxy_app(puerto, serial)
        abrir_tiktok(puerto, serial)
    except Exception as error:
        log(f"  [{serial}] Error al preparar la placa: {error}")
        return resultado

    for j in range(videos_por_placa):
        log(f"  [{serial}] Video {j+1}/{videos_por_placa}")
        try:
            captura = capturar_pantalla(puerto, serial)
            resultado['evaluaciones_vision'] += 1
            veredicto = evaluar_con_vision(captura)
        except Exception as e:
            log(f"  [{serial}] Error en captura: {e}")
            break

        if veredicto == "BLOQUEO":
            resultado.update(estado="bloqueada", bloqueos=1)
            log(f"  [{serial}] Vision detectó BLOQUEO. Freno la placa.")
            try:
                telemetria_local.registrar_evento(serial, "FRENO_BLOQUEO", "BLOQUEO", False, costo_estimado_usd=0.0002)
            except Exception: pass
            break

        dio_like = random.random() < 0.8
        comento = random.random() < 0.5

        try:
            if dio_like:
                resultado["likes_intentados"] += 1
                hacer_like(puerto, serial)
            if comento:
                resultado["comentarios_intentados"] += 1
                hacer_comentario(puerto, serial)
            hacer_scroll(puerto, serial)
        except Exception as error:
            log(f"  [{serial}] Error durante el video: {error}")
            break
        resultado["scrolls"] += 1

        try:
            if dio_like and comento:
                telemetria_local.registrar_evento(serial, "PASS_LIKE_COMMENT_SCROLL", "PASS", True, costo_estimado_usd=0.0002)
            elif comento:
                telemetria_local.registrar_evento(serial, "PASS_COMMENT_SCROLL", "PASS", True, costo_estimado_usd=0.0002)
            elif dio_like:
                telemetria_local.registrar_evento(serial, "PASS_LIKE_SCROLL", "PASS", True, costo_estimado_usd=0.0002)
            else:
                telemetria_local.registrar_evento(serial, "PASS_SCROLL", "PASS", True, costo_estimado_usd=0.0002)
        except Exception as e:
            log(f"  Advertencia telemetria: {e}")

    else:
        resultado["estado"] = "completada"
    return resultado


def ejecutar_tanda(placas: list, videos_por_placa, *, max_workers=3, reports_dir=None):
    if not 1 <= max_workers <= 3:
        raise ValueError("La concurrencia debe estar entre 1 y 3")
    if not isinstance(videos_por_placa, int) or videos_por_placa < 1:
        raise ValueError("La cantidad de videos debe ser positiva")

    unicas = {}
    for placa in placas:
        unicas.setdefault(placa["serial"], placa)
    total = len(unicas)
    resultados = []
    tanda_id = uuid4().hex

    def informar(estado, reporte=None):
        progreso = dict(total=total, terminadas=len(resultados),
                        exitos=sum(r["estado"] == "completada" for r in resultados),
                        estado=estado)
        if reporte:
            progreso["reporte"] = reporte
        print("TANDA_PROGRESO " + json.dumps(progreso), flush=True)

    informar("en_curso")
    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="placa") as pool:
        tareas = {
            pool.submit(procesar_placa, p["puerto"], serial, videos_por_placa): serial
            for serial, p in unicas.items()
        }
        for tarea in as_completed(tareas):
            serial = tareas[tarea]
            try:
                resultado = tarea.result()
            except Exception as error:
                print(f"ERROR en placa {serial}: {error}", flush=True)
                resultado = dict(estado="error", likes_intentados=0, comentarios_intentados=0,
                                 scrolls=0, bloqueos=0, evaluaciones_vision=0)
            resultados.append(dict(serial=serial, **resultado))
            informar("en_curso")

    totales = {campo: sum(r[campo] for r in resultados)
               for campo in ("likes_intentados", "comentarios_intentados",
                             "scrolls", "bloqueos", "evaluaciones_vision")}
    reporte = {
        "tanda_id": tanda_id,
        "placas_total": total,
        "placas_exitosas": sum(r["estado"] == "completada" for r in resultados),
        "placas_bloqueadas": sum(r["estado"] == "bloqueada" for r in resultados),
        "placas_con_error": sum(r["estado"] == "error" for r in resultados),
        "costo_openai_estimado_usd": round(totales["evaluaciones_vision"] * 0.0002, 6),
        **totales,
        "placas": resultados,
    }
    directorio = Path(reports_dir) if reports_dir else Path(__file__).resolve().parent / "reports"
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"tanda-{tanda_id}.json"
    temporal = destino.with_suffix(".tmp")
    temporal.write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")
    temporal.replace(destino)
    informar("finalizada", destino.name)
    print(f"Reporte de tanda: {destino}", flush=True)
    return reporte


# ==========================================
# 4. PRUEBA DIRIGIDA
# ==========================================
def prueba_dirigida(placas_vivas, serial_predefinido=None, videos_por_placa=5):
    print("\n--- MODO PRUEBA DIRIGIDA ---")
    serial_target = serial_predefinido or input("Serial de la placa: ").strip()
    placa = next((p for p in placas_vivas if p["serial"] == serial_target), None)

    if not placa:
        print(f"ERROR: Placa {serial_target} no encontrada.")
        return

    os.makedirs('logs', exist_ok=True)
    log_file = f"logs/prueba_dirigida_{serial_target.replace(':', '_').replace('.', '_')}.log"

    with open(log_file, 'w', encoding='utf-8') as log:
        log.write(f"Prueba dirigida: {datetime.now()}\n")
        log.write(f"Videos a procesar: {videos_por_placa}\n")
        procesar_placa(placa["puerto"], serial_target, videos_por_placa, log)

    print(f"\nPrueba completada. Log: {log_file}")

# ==========================================
# EJECUCION
# ==========================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Calentador TikTok")
    parser.add_argument("--serial", type=str, help="Serial para prueba dirigida", default=None)
    parser.add_argument("--limite", type=int, help="Limite de placas", default=None)
    parser.add_argument("--videos", type=int, help="Cantidad de videos por placa (default 5)", default=5)
    parser.add_argument("--concurrencia", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()

    placas_vivas = obtener_placas_conectadas()

    if len(placas_vivas) > 0:
        if args.serial:
            prueba_dirigida(placas_vivas, serial_predefinido=args.serial, videos_por_placa=args.videos)
        elif args.limite:
            ejecutar_tanda(placas_vivas[:args.limite], args.videos, max_workers=args.concurrencia)
        else:
            print(f"\nCantidad de videos por placa (default {args.videos}):")
            v_input = input("> ")
            videos = int(v_input) if v_input.isdigit() else args.videos

            print("\nOpciones:")
            print("  1. Tanda normal")
            print("  2. Prueba dirigida")
            opcion = input("Elige (1/2): ").strip()

            if opcion == "2":
                prueba_dirigida(placas_vivas, videos_por_placa=videos)
            else:
                cantidad = input(f"¿Cuántas placas? (1-{len(placas_vivas)}): ")
                try:
                    ejecutar_tanda(placas_vivas[:int(cantidad)], videos, max_workers=args.concurrencia)
                except ValueError:
                    print("Número inválido.")

        try:
            if hasattr(telemetria_local, 'generar_resumen'):
                print("\nGenerando reporte diario...")
                telemetria_local.generar_resumen()
        except Exception as e:
            print(f"No se pudo generar el resumen diario: {e}")
    else:
        print("No hay placas. Revisa Panda.")