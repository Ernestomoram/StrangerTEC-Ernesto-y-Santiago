import sys
import time
from machine import Pin, PWM


BUZZER_ACTIVO = True

# Pines
PIN_DATA  = 0
PIN_CLK   = 1
PIN_CLR   = 2
PIN_LED14 = 10
PIN_LED15 = 11
PIN_LED16 = 12
PIN_BOTON = 15
PIN_MODO  = 14
PIN_BUZZ  = 22

# Inicializar pines
data_pin = Pin(PIN_DATA,  Pin.OUT)
clk_pin  = Pin(PIN_CLK,   Pin.OUT)
clr_pin  = Pin(PIN_CLR,   Pin.OUT)

led14 = Pin(PIN_LED14, Pin.OUT)
led15 = Pin(PIN_LED15, Pin.OUT)
led16 = Pin(PIN_LED16, Pin.OUT)

boton    = Pin(PIN_BOTON, Pin.IN, Pin.PULL_UP)
modo_pin = Pin(PIN_MODO,  Pin.IN, Pin.PULL_UP)

# CLR en HIGH = shift registers operan normalmente
clr_pin.value(1)

# LEDs directos apagados al inicio
led14.value(0)
led15.value(0)
led16.value(0)

# Buzzer 
if BUZZER_ACTIVO:
    buzzer_pin = Pin(PIN_BUZZ, Pin.OUT)
    buzzer_pin.value(0)
else:
    buzzer_pwm = PWM(Pin(PIN_BUZZ))
    buzzer_pwm.freq(700)
    buzzer_pwm.duty_u16(0)



UNIDAD = 0.2   # segundos; se actualiza con comando UNIDAD:<n>



MORSE = {
    'A': '.-',    'B': '-...',  'C': '-.-.',  'D': '-..',
    'E': '.',     'F': '..-.',  'G': '--.',   'H': '....',
    'I': '..',    'J': '.---',  'K': '-.-',   'L': '.-..',
    'M': '--',    'N': '-.',    'O': '---',   'P': '.--.',
    'Q': '--.-',  'R': '.-.',   'S': '...',   'T': '-',
    'U': '..-',   'V': '...-',  'W': '.--',   'X': '-..-',
    'Y': '-.--',  'Z': '--..',
    '0': '-----', '1': '.----', '2': '..---', '3': '...--',
    '4': '....-', '5': '.....', '6': '-....', '7': '--...',
    '8': '---..',  '9': '----.',
    '+': '.-.-.',  '-': '-....-', ' ': '/'
}
MORSE_INV = {v: k for k, v in MORSE.items()}


#  MAPA DE leds
#  Bits 0-12 → U1+U2 encadenados (13 salidas)
#  Bits 13-15 → pines directos GP10, GP11, GP12


# Cada caracter mapea a (columna, fila)
# columna: bit 0-12 en shift registers U1+U2
# fila: 1=LED14 (GP10), 2=LED15 (GP11), 3=LED16 (GP12)
LED_MAP = {
    # Fila 1: A C E G I K M O Q S U W Y
    'A': (0,  1), 'C': (1,  1), 'E': (2,  1), 'G': (3,  1),
    'I': (4,  1), 'K': (5,  1), 'M': (6,  1), 'O': (7,  1),
    'Q': (8,  1), 'S': (9,  1), 'U': (10, 1), 'W': (11, 1), 'Y': (12, 1),
    # Fila 2: B D F H J L N P R T V X Z
    'B': (0,  2), 'D': (1,  2), 'F': (2,  2), 'H': (3,  2),
    'J': (4,  2), 'L': (5,  2), 'N': (6,  2), 'P': (7,  2),
    'R': (8,  2), 'T': (9,  2), 'V': (10, 2), 'X': (11, 2), 'Z': (12, 2),
    # Fila 3: 0 1 2 3 4 5 6 7 8 9 - +
    '0': (0,  3), '1': (1,  3), '2': (2,  3), '3': (3,  3),
    '4': (4,  3), '5': (5,  3), '6': (6,  3), '7': (7,  3),
    '8': (8,  3), '9': (9,  3), '-': (10, 3), '+': (11, 3),
}

# LEDs de fila: indican en cual fila esta el caracter
LED_FILA = {1: led14, 2: led15, 3: led16}


def buzzer_on():
    if BUZZER_ACTIVO:
        buzzer_pin.value(1)
    else:
        buzzer_pwm.duty_u16(32768)

def buzzer_off():
    if BUZZER_ACTIVO:
        buzzer_pin.value(0)
    else:
        buzzer_pwm.duty_u16(0)

def buzzer_tono(duracion_ms: int, freq: int = 700):
    #Suena el buzzer pasivo a una frecuencia durante duracion_ms.
    if not BUZZER_ACTIVO:
        buzzer_pwm.freq(freq)
    buzzer_on()
    time.sleep_ms(duracion_ms)
    buzzer_off()

#  FUNCIONES DE LEDs

def apagar_leds_directos():
    led14.value(0)
    led15.value(0)
    led16.value(0)

def limpiar_leds():
    #Apaga todos los LEDs (shift registers + directos).
    clr_pin.value(0)
    time.sleep_ms(1)
    clr_pin.value(1)
    apagar_leds_directos()

def desplazar_bits(valor_13bits: int):
    #Envía 13 bits a U1+U2 encadenados, MSB primero.
    for i in range(12, -1, -1):
        data_pin.value((valor_13bits >> i) & 1)
        clk_pin.value(1)
        time.sleep_us(5)
        clk_pin.value(0)
        time.sleep_us(5)

def encender_led(caracter: str):
    #Enciende dos LEDs al mismo tiempo para indicar el caracter:
    #LED de columna (shift register): CUAL posicion en la fila
    #LED de fila (pin directo): en CUAL fila esta (1, 2 o 3)
    #Ejemplo: 'B' -> columna 0, fila 2 -> enciende bit 0 + LED15

    limpiar_leds()
    c = caracter.upper()
    if c not in LED_MAP:
        return
    columna, fila = LED_MAP[c]
    # Encender LED de columna via shift register
    desplazar_bits(1 << columna)
    # Encender LED de fila via pin directo
    LED_FILA[fila].value(1)

def mostrar_frase_en_leds(frase: str):
    #Muestra la frase letra por letra en el panel de LEDs.
    tiempo_letra = UNIDAD * 3
    for c in frase.upper():
        if c == ' ':
            limpiar_leds()
            time.sleep(UNIDAD * 7)
        elif c in LED_MAP:
            encender_led(c)
            time.sleep(tiempo_letra)
            limpiar_leds()
            time.sleep(UNIDAD * 3)
    limpiar_leds()

#  REPRODUCCIÓN MORSE POR BUZZER (MODO SONIDO)


def reproducir_simbolo_buzzer(simbolo: str):
    #Reproduce un punto o raya con el buzzer.
    if simbolo == '.':
        buzzer_on()
        time.sleep(UNIDAD)
        buzzer_off()
    elif simbolo == '-':
        buzzer_on()
        time.sleep(UNIDAD * 3)
        buzzer_off()
    time.sleep(UNIDAD)   # pausa entre símbolos

def reproducir_frase_en_buzzer(frase: str):
    #Reproduce la frase completa en código Morse usando el buzzer.
    #Respeta la temporización estándar:
    #punto  = 1 unidad
    #raya   = 3 unidades
    #entre símbolos de un carácter = 1 unidad (ya incluido en reproducir_simbolo_buzzer)
    #entre caracteres = 3 unidades (= 1 pausa interna + 2 extra)
    #entre palabras   = 7 unidades (= 1 pausa interna + 6 extra)
    
    for c in frase.upper():
        if c == ' ':
            # Espacio entre palabras: 7 unidades total
            # (ya hay 1 de la última pausa de símbolo → agregar 6)
            time.sleep(UNIDAD * 6)
        elif c in MORSE:
            codigo = MORSE[c]
            for i, simbolo in enumerate(codigo):
                reproducir_simbolo_buzzer(simbolo)
            # Pausa entre caracteres: 3 unidades total
            # (ya hay 1 de la última pausa de símbolo → agregar 2)
            time.sleep(UNIDAD * 2)

#  CAPTURA MORSE DEL BOTÓN (sin bloqueo serial)

def capturar_morse(timeout_silencio: float = 3.0) -> str:
    #Captura presiones del botón S1 y construye el Morse.
    #Retorna el Morse crudo cuando el silencio supera timeout_silencio.

    #IMPORTANTE: No llama a sys.stdin.read() durante la captura
    #para evitar bloqueos en la lectura del botón.
    
    morse_raw    = ""
    letra_actual = ""
    t_soltar     = None
    ingresando   = False

    sys.stdout.write("ESPERANDO_MORSE\n")

    while True:

        # Botón presionado 
        if boton.value() == 0:
            buzzer_on()
            t_press = time.ticks_ms()

            # Espera activa hasta que suelte (sin leer serial)
            while boton.value() == 0:
                time.sleep_ms(5)

            buzzer_off()

            duracion_ms = time.ticks_diff(time.ticks_ms(), t_press)
            t_soltar    = time.ticks_ms()
            ingresando  = True

            umbral_ms = int(UNIDAD * 2 * 1000)   # 2 unidades en ms
            simbolo   = '.' if duracion_ms < umbral_ms else '-'
            letra_actual += simbolo
            sys.stdout.write("SIMBOLO:{}\n".format(simbolo))

        # Análisis de silencios 
        elif ingresando and t_soltar is not None:
            silencio_ms = time.ticks_diff(time.ticks_ms(), t_soltar)

            umbral_letra_ms   = int(UNIDAD * 3 * 1000)
            umbral_palabra_ms = int(UNIDAD * 7 * 1000)
            umbral_fin_ms     = int(timeout_silencio * 1000)

            # Fin de letra
            if silencio_ms >= umbral_letra_ms and letra_actual:
                if morse_raw and not morse_raw.endswith("   "):
                    morse_raw += " "
                morse_raw    += letra_actual
                sys.stdout.write("LETRA:{}\n".format(letra_actual))
                letra_actual  = ""

            # Espacio entre palabras
            if silencio_ms >= umbral_palabra_ms and not morse_raw.endswith("   "):
                morse_raw += "   "
                sys.stdout.write("PALABRA\n")

            # Fin de entrada por timeout
            if silencio_ms >= umbral_fin_ms:
                if letra_actual:
                    if morse_raw and not morse_raw.endswith('   '):
                        morse_raw += " "
                    morse_raw   += letra_actual
                    letra_actual = ""
                break

        time.sleep_ms(10)   # revisión cada 10 ms

    return morse_raw.strip()



def morse_a_texto(morse_raw: str) -> str:
    palabras  = morse_raw.strip().split("   ")
    resultado = ""
    for palabra in palabras:
        for codigo in palabra.strip().split(" "):
            codigo = codigo.strip()
            if codigo and codigo in MORSE_INV:
                resultado += MORSE_INV[codigo]
        resultado += " "
    return resultado.strip()

#  LECTURA SERIAL NO BLOQUEANTE


_serial_buf = ""

def leer_linea_serial():
    #Lee bytes disponibles en el buffer USB serial y retorna la primera línea completa encontrada. No bloquea.

    global _serial_buf
    try:
        chunk = sys.stdin.read(64)
        if chunk:
            _serial_buf += chunk
    except Exception:
        pass

    if '\n' in _serial_buf:
        idx         = _serial_buf.index('\n')
        linea       = _serial_buf[:idx].strip()
        _serial_buf = _serial_buf[idx + 1:]
        return linea if linea else None

    return None

#  TEST DE HARDWARE AL ENCENDER


def test_boton_y_buzzer():
   # Espera 3 segundos. Si el jugador presiona el botón, hace sonar el buzzer y enciende todos los LEDs como confirmación de que el hardware funciona.
    
    sys.stdout.write("TEST:esperando boton 3s\n")
    t0 = time.ticks_ms()

    while time.ticks_diff(time.ticks_ms(), t0) < 3000:
        if boton.value() == 0:
            buzzer_on()
            desplazar_bits(0b1111111111111)   # enciende todas las columnas
            led14.value(1)  # fila 1
            led15.value(1)  # fila 2
            led16.value(1)  # fila 3
            time.sleep_ms(500)
            buzzer_off()
            limpiar_leds()
            sys.stdout.write("TEST:boton OK\n")
            return
        time.sleep_ms(20)

    sys.stdout.write("TEST:sin presion (normal)\n")

#  BUCLE PRINCIPAL

def main():
    global UNIDAD

    # Detecta modo por el dipswitch S2
    modo = "versus" if modo_pin.value() == 1 else "local"

    # Test de hardware al encender
    test_boton_y_buzzer()

    # Avisa a la PC que está lista
    sys.stdout.write("MODO:{}\n".format(modo))
    sys.stdout.write("LISTO\n")

    limpiar_leds()
    frase_actual = ""

    while True:
        linea = leer_linea_serial()

        if linea is None:
            time.sleep_ms(10)
            continue

        # FRASE:<texto> 
        if linea.startswith("FRASE:"):
            frase_actual = linea[6:].strip().upper()
            sys.stdout.write("LISTO\n")

        # SHOW  muestra frase en LEDs
        elif linea == "SHOW":
            if frase_actual:
                mostrar_frase_en_leds(frase_actual)
            sys.stdout.write("LISTO\n")

        #  PLAY  reproduce frase en buzzer 
        elif linea == "PLAY":
            if frase_actual:
                reproducir_frase_en_buzzer(frase_actual)
            sys.stdout.write("LISTO\n")

        #  CAPTURAR  captura Morse del botón 
        elif linea == "CAPTURAR":
            morse_raw = capturar_morse(timeout_silencio=3.0)
            texto     = morse_a_texto(morse_raw)
            sys.stdout.write("MORSE:{}\n".format(morse_raw))
            sys.stdout.write("TEXTO:{}\n".format(texto))

        # UNIDAD:<segundos> 
        elif linea.startswith("UNIDAD:"):
            try:
                UNIDAD = float(linea[7:])
                sys.stdout.write("UNIDAD_OK:{}\n".format(UNIDAD))
            except Exception:
                sys.stdout.write("ERROR:unidad invalida\n")

        # LED:<letra>  prueba individual
        elif linea.startswith("LED:"):
            c = linea[4:].strip().upper()
            encender_led(c)
            sys.stdout.write("LED_ON:{}\n".format(c))

        # LEDS_OFF 
        elif linea == "LEDS_OFF":
            limpiar_leds()
            sys.stdout.write("LISTO\n")

        # PING 
        elif linea == "PING":
            sys.stdout.write("PONG\n")

        #  MODO → releer dipswitch 
        elif linea == "MODO":
            modo = "versus" if modo_pin.value() == 1 else "local"
            sys.stdout.write("MODO:{}\n".format(modo))

        #  TEST → probar hardware manualmente 
        elif linea == "TEST":
            test_boton_y_buzzer()
            sys.stdout.write("LISTO\n")


if __name__ == "__main__":
    main()
