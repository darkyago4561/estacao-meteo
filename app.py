import os
import re
import threading
import time
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import serial
import serial.tools.list_ports

app = Flask(__name__)
app.config['SECRET_KEY'] = 'meteo-secreto-123'
socketio = SocketIO(app, cors_allowed_origins="*")

PORTA_MICROBIT = None
VELOCIDADE_SERIAL = 115200
dados_atuais = {
    "temperatura": None,
    "umidade": None,
    "pressao": None,
    "luminosidade": None,
    "atmosferica": None,
    "atualizado_em": None
}
historico = []
ser = None
ler_serial_ativo = False


def detectar_porta_microbit():
    portas = serial.tools.list_ports.comports()
    for p in portas:
        nome = (p.description or "").lower()
        if "micro:bit" in nome or "serial" in nome or "usb" in nome:
            return p.device
    return None


def ler_serial_microbit():
    global ser, ler_serial_ativo, dados_atuais, historico
    while ler_serial_ativo:
        if ser is None or not ser.is_open:
            porta = detectar_porta_microbit()
            if porta:
                try:
                    ser = serial.Serial(porta, VELOCIDADE_SERIAL, timeout=1)
                    print(f"[SERIAL] Conectado em {porta}")
                    socketio.emit('status_serial', {'conectado': True, 'porta': porta})
                except Exception as e:
                    print(f"[SERIAL] Erro ao abrir {porta}: {e}")
                    ser = None
                    socketio.emit('status_serial', {'conectado': False, 'erro': str(e)})
            time.sleep(2)
            continue

        try:
            linha = ser.readline()
            if linha:
                texto = linha.decode('utf-8', errors='ignore').strip()
                if texto:
                    processar_dado_serial(texto)
        except Exception as e:
            print(f"[SERIAL] Erro leitura: {e}")
            ser = None
            socketio.emit('status_serial', {'conectado': False})
        time.sleep(0.1)


def processar_dado_serial(texto):
    global dados_atuais, historico
    agora = datetime.now().strftime("%H:%M:%S")

    padrao = re.findall(r'(\w+)\s*[:=]\s*([\d.]+)', texto, re.IGNORECASE)
    atualizou = False

    for chave, valor in padrao:
        chave = chave.lower()
        if chave in ('temperatura', 'temp'):
            dados_atuais['temperatura'] = float(valor)
            atualizou = True
        elif chave in ('umidade', 'hum', 'humidity'):
            dados_atuais['umidade'] = float(valor)
            atualizou = True
        elif chave in ('pressao', 'pressure', 'press'):
            dados_atuais['pressao'] = float(valor)
            atualizou = True
        elif chave in ('luminosidade', 'luz', 'light'):
            dados_atuais['luminosidade'] = float(valor)
            atualizou = True
        elif chave in ('atmosferica', 'atmos'):
            dados_atuais['atmosferica'] = float(valor)
            atualizou = True

    if atualizou:
        dados_atuais['atualizado_em'] = agora
        registro = dict(dados_atuais)
        historico.append(registro)
        if len(historico) > 100:
            historico.pop(0)
        socketio.emit('novo_dado', dados_atuais)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/dados', methods=['GET'])
def api_dados():
    return jsonify(dados_atuais)


@app.route('/api/historico', methods=['GET'])
def api_historico():
    return jsonify(historico)


@app.route('/api/enviar', methods=['POST'])
def api_enviar():
    global dados_atuais, historico
    conteudo = request.get_json(force=True)
    agora = datetime.now().strftime("%H:%M:%S")
    for chave in ('temperatura', 'umidade', 'pressao', 'luminosidade', 'atmosferica'):
        if chave in conteudo:
            dados_atuais[chave] = float(conteudo[chave])
    dados_atuais['atualizado_em'] = agora
    historico.append(dict(dados_atuais))
    if len(historico) > 100:
        historico.pop(0)
    socketio.emit('novo_dado', dados_atuais)
    return jsonify({'status': 'ok'})


mensagens_chat = []


@app.route('/api/chat', methods=['GET'])
def api_chat():
    return jsonify(mensagens_chat[-50:])


@app.route('/api/chat', methods=['POST'])
def api_chat_post():
    conteudo = request.get_json(force=True)
    usuario = conteudo.get('usuario', 'Anônimo')
    texto = conteudo.get('texto', '')
    mensagem = {
        'usuario': usuario,
        'texto': texto,
        'hora': datetime.now().strftime("%H:%M:%S")
    }
    mensagens_chat.append(mensagem)
    socketio.emit('novo_chat', mensagem)
    return jsonify({'status': 'ok'})


if __name__ == '__main__':
    ler_serial_ativo = True
    t = threading.Thread(target=ler_serial_microbit, daemon=True)
    t.start()
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)