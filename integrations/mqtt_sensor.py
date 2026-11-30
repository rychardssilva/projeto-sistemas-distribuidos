"""Assina o broker informado pelo professor e confirma após persistir no InfluxDB."""
import json
import os
from pathlib import Path
import time
from integrations.sensor_input import receive, settings


def run(config):
    import paho.mqtt.client as mqtt
    options = config['mqtt']
    if not options.get('host') or not options.get('topic'): raise ValueError('Informe broker e tópico MQTT')
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=options['client_id'], clean_session=False, manual_ack=True)
    client.reconnect_delay_set(min_delay=2, max_delay=30)
    if options.get('tls', True): client.tls_set(ca_certs=options.get('ca_file') or None)
    if options.get('username'):
        path = Path(os.getenv('MQTT_PASSWORD_FILE', '/config/mqtt-password'))
        client.username_pw_set(options['username'], path.read_text(encoding='utf-8').strip() if path.is_file() else '')
    def connected(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure: print(json.dumps({'mqtt': 'conexao_recusada'}), flush=True)
        else: client.subscribe(options['topic'], qos=1)
    def subscribed(client, userdata, mid, reason_codes, properties):
        print(json.dumps({'mqtt': 'assinatura_recusada' if any(code.is_failure for code in reason_codes) else 'aguardando_leituras'}), flush=True)
    def message(client, userdata, message):
        try:
            if len(message.payload) > 256 * 1024: raise ValueError('Mensagem acima do limite')
            result = receive(json.loads(message.payload), config, 'mqtt')
        except (ValueError, KeyError, TypeError, UnicodeError):
            # Dados inválidos não podem bloquear indefinidamente a assinatura.
            print(json.dumps({'mqtt': 'dados_invalidos', 'orientacao': 'confira campos, horario e unidades'}), flush=True)
            client.ack(message.mid, message.qos)
            return
        except Exception:
            # Sem confirmação: o broker pode reenviar mensagens QoS 1 após reconectar.
            print(json.dumps({'mqtt': 'armazenamento_indisponivel'}), flush=True)
            client.disconnect()
            return
        client.ack(message.mid, message.qos)
        print(json.dumps({'mqtt': 'recebido', **result}), flush=True)
    client.on_connect = connected; client.on_subscribe = subscribed; client.on_message = message
    client.connect(options['host'], int(options.get('port', 8883)), keepalive=30)
    try:
        while True:
            current = settings()
            if current != config or not current.get('enabled'): break
            result = client.loop(timeout=1)
            if result != mqtt.MQTT_ERR_SUCCESS: break
    finally: client.disconnect()


def main():
    while True:
        try:
            config = settings()
            if config.get('enabled') and config.get('mode') == 'mqtt': run(config)
        except Exception:
            print(json.dumps({'mqtt': 'falha', 'orientacao': 'confira broker, credenciais, TLS e armazenamento'}), flush=True)
        time.sleep(5)


if __name__ == '__main__': main()
