import os
from dotenv import load_dotenv
load_dotenv()

AGENTS = {
    'riesgos': {'url': os.getenv('A2A_RISK_URL', 'http://127.0.0.1:8001'), 'port': 8001,
                'skill': 'evaluar-riesgos', 'description': 'Evalúa riesgos operativos y de seguridad'},
    'cumplimiento': {'url': os.getenv('A2A_COMPLIANCE_URL', 'http://127.0.0.1:8002'), 'port': 8002,
                    'skill': 'revisar-cumplimiento', 'description': 'Revisa requisitos de cumplimiento y privacidad'},
    'finanzas': {'url': os.getenv('A2A_FINANCE_URL', 'http://127.0.0.1:8003'), 'port': 8003,
                 'skill': 'evaluar-finanzas', 'description': 'Evalúa costes y viabilidad financiera'},
}
