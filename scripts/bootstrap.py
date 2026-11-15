"""Prepara os serviços com tentativas limitadas de prontidão; preserva os dados existentes."""
import subprocess
import time

def main():
    for service in ('auth', 'measurements', 'media', 'analysis'):
        for attempt in range(60):
            result = subprocess.run(['docker', 'compose', 'exec', '-T', service, 'flask', '--app', f'services.{service}.app', 'seed'], capture_output=True, text=True)
            if result.returncode == 0:
                print(service+': prepared', flush=True)
                break
            if attempt % 6 == 0: print(service+': waiting for dependencies', flush=True)
            time.sleep(3)
        else: raise RuntimeError(service+': preparation failed. Inspect service logs; data preserved.')

if __name__ == '__main__': main()
