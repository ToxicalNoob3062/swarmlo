import zeroconf
import socket
import netifaces
import time
import random
import requests
import sys
import json
import traceback

class MyListener(zeroconf.ServiceListener):    
    def __init__(self, rootObject: 'LocalServiceDiscovery'):
        self.rootObject = rootObject

    def add_service(self, _, service_type, name):
        service_info = self.rootObject.get_service_info(name)
        if service_info:
            self.rootObject.services[name] = service_info

    def remove_service(self, _, service_type, name):
        if name in self.rootObject.services:
            del self.rootObject.services[name]
        else:
            print(f"Service {name} removal attempted but not found in cache")

    def update_service(self, _, service_type, name):
        service_info = self.rootObject.get_service_info(name)
        if service_info:
            self.rootObject.services[name] = service_info

class LocalServiceDiscovery: 
    @staticmethod
    def get_random_name():
        adjectives = ['quick', 'lazy', 'sleepy', 'noisy', 'hungry']
        nouns = ['fox', 'dog', 'head', 'leg', 'tail']
        return f"{random.choice(adjectives)}-{random.choice(nouns)}-{random.randint(1000, 9999)}"
    
    @staticmethod
    def get_physical_ip_addresses():
        ip_addresses = []
        filter_prefixes = ('lo', 'utun', 'awdl', 'bridge', 'llw', 'gif', 'stf', 'ap', 'p2p', 'vnic', 'vmnet', 'vboxnet')
        for interface in netifaces.interfaces():
            if interface.startswith(filter_prefixes):
                continue
            addresses = netifaces.ifaddresses(interface)
            if netifaces.AF_INET in addresses:
                for addr in addresses[netifaces.AF_INET]:
                    ip_addresses.append({'interface': interface, 'ip': addr['addr']})
        return ip_addresses
    
    def __init__(self):
        self.zeroconf = zeroconf.Zeroconf()
        self.services = {}
        
    def register_service(self, service_type, port, properties=None):
        ips = self.get_physical_ip_addresses()
        if not ips:
            raise RuntimeError("No physical network interfaces found.")
        addresses = [socket.inet_aton(ip['ip']) for ip in ips]
        name = self.get_random_name()
        info = zeroconf.ServiceInfo(
            service_type,
            name + '.' + service_type,
            addresses=addresses,
            port=port,
            properties=properties or {}
        )
        self.zeroconf.register_service(info)
        return name

    def unregister_service(self, name):
        info = self.services.get(name)
        if info:
            self.zeroconf.unregister_service(info)
            
    def retrieve_services(self, service_type, timeout=2):
        zeroconf.ServiceBrowser(self.zeroconf, service_type, MyListener(self))
        time.sleep(timeout)
        return self.services.copy()

    def get_service_info(self, service_name):
        info = self.zeroconf.get_service_info('_homecast._tcp.local.', service_name)
        if info:
            # for each address try to ping it on the port specified in the service info via http
            addresses = info.parsed_addresses()
            service_found_at = ''
            for addr in addresses:
                try:
                    response = requests.get(f"http://{addr}:{info.port}/", timeout=1)
                    if response.status_code == 200:
                        service_found_at = addr
                        break
                except requests.RequestException:
                    pass
            if service_found_at != '':
                return zeroconf.ServiceInfo(
                    info.type,
                    info.name,
                    addresses=[socket.inet_aton(service_found_at)],
                    port=info.port,
                    properties=info.properties
                )     
        return None
    
    def close(self):
        self.zeroconf.close()
        
# for interactivity though pipes
def send_response(response):
    sys.stdout.write(json.dumps(response) + "\n")
    sys.stdout.flush()

instance = LocalServiceDiscovery()
attached = True
service_name = instance.register_service("_homecast._tcp.local.", 54321, {
    'path': '/',
    'protocol': 'http',
})
send_response({"status": "attached", "service": service_name})

try:
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                # EOF reached, break loop to clean up
                break
            query = line.strip()
            cmd = json.loads(query)

            if cmd["action"] == "scan":
                services = instance.retrieve_services("_homecast._tcp.local.")
                send_response({"discovered_services": list(services.keys())})

            elif cmd["action"] == "detach" and attached:
                instance.unregister_service(service_name)
                attached = False
                send_response({"status": "detached"})

            elif cmd["action"] == "attach":
                if attached:
                    send_response({"error": "already attached"})
                    continue
                service_name = instance.register_service("_homecast._tcp.local.", 8000, {
                    'path': '/',
                    'protocol': 'http',
                })
                attached = True
                send_response({"status": "attached", "service": service_name})

            elif cmd["action"] == "cache":
                send_response({"cache": list(instance.services.keys())})

            elif cmd["action"] == "info":
                svc = cmd.get("service")
                info = instance.services.get(svc)
                if info:
                    send_response({
                        "service": svc,
                        "host": info.parsed_addresses()[0],
                        "port": info.port,
                        "properties": {k.decode(): v.decode() for k, v in info.properties.items()}
                    })
                else:
                    send_response({"error": "service not found"})
            else:
                send_response({"error": "unknown command"})
        except Exception as e:
            error_trace = traceback.format_exc()
            send_response({"error": str(e), "traceback": error_trace})
except KeyboardInterrupt:
    pass
finally:
    print("Shutting down service discovery...")
    instance.unregister_service(service_name)
    instance.close()