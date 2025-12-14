#!/usr/bin/env python3
"""
Mini Cloud KVM – Version améliorée, sécurisée et robuste
"""

import os, subprocess, tempfile, time, crypt, threading
from shutil import which
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import libvirt

############################################################
# CONFIGURATION
############################################################

# Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET_KEY", "CHANGER-MOI-EN-PROD")

# Répertoires
IMAGE_DIR = "/var/lib/libvirt/images"
DEFAULT_ISO = os.path.join(IMAGE_DIR, "ubuntu-22.04.5-live-server-amd64.iso")

# Vérifier que IMAGE_DIR existe
if not os.path.isdir(IMAGE_DIR):
    raise RuntimeError(f"Le dossier {IMAGE_DIR} n'existe pas. Crée-le et donne les permissions nécessaires.")

# Programmes externes
CLOUD_LOCALDS = which("cloud-localds")
GENISO = which("genisoimage") or which("mkisofs")

if not CLOUD_LOCALDS and not GENISO:
    raise RuntimeError("Ni cloud-localds ni genisoimage ne sont installés. Installez-les.")

# Mutex pour éviter les conflits sur virt-install
vm_lock = threading.Lock()


############################################################
# LIBVIRT HELPERS
############################################################

def get_conn():
    """Connexion sécurisée à libvirt"""
    try:
        return libvirt.open("qemu:///system")
    except Exception as e:
        app.logger.error(f"Erreur libvirt: {e}")
        return None


def hash_password(password: str):
    """Hash SHA-512 pour cloud-init"""
    salt = crypt.mksalt(crypt.METHOD_SHA512)
    return crypt.crypt(password, salt)


############################################################
# CLOUD-INIT ISO
############################################################

def create_cloud_init_iso(hostname, username, password=None, ssh_key=None):
    """Créer un fichier cloud-init ISO robuste"""

    user_data = [
        "#cloud-config",
        f"hostname: {hostname}",
        "manage_etc_hosts: true",
        "users:",
        f"  - name: {username}",
        "    sudo: ALL=(ALL) NOPASSWD:ALL",
        "    lock_passwd: false",
    ]

    if password:
        hashed = hash_password(password)
        user_data.append(f"    passwd: \"{hashed}\"")
        user_data.append("    ssh_pwauth: true")
        user_data.append("chpasswd:\n  expire: true")

    if ssh_key:
        user_data.append("    ssh_authorized_keys:")
        user_data.append(f"      - {ssh_key}")

    # Install qemu-agent
    user_data += [
        "package_update: true",
        "packages:",
        "  - qemu-guest-agent",
        "runcmd:",
        "  - [systemctl, enable, qemu-guest-agent]",
        "  - [systemctl, start, qemu-guest-agent]",
        "final_message: 'VM prête.'"
    ]

    metadata = f"instance-id: {hostname}\nlocal-hostname: {hostname}\n"

    # Temp directory
    tempdir = tempfile.mkdtemp(prefix="cloudinit-")
    ud = os.path.join(tempdir, "user-data")
    md = os.path.join(tempdir, "meta-data")

    with open(ud, "w") as f:
        f.write("\n".join(user_data))
    with open(md, "w") as f:
        f.write(metadata)

    iso_path = os.path.join(IMAGE_DIR, f"{hostname}-seed.iso")

    try:
        if CLOUD_LOCALDS:
            subprocess.check_output(["cloud-localds", iso_path, ud, md])
        else:
            subprocess.check_output([
                GENISO, "-output", iso_path, "-volid", "CIDATA",
                "-joliet", "-rock", ud, md
            ])
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Erreur création ISO cloud-init: {e}")

    finally:
        # nettoyage
        try: os.remove(ud)
        except: pass
        try: os.remove(md)
        except: pass
        try: os.rmdir(tempdir)
        except: pass

    return iso_path


############################################################
# VIRT-INSTALL
############################################################

def launch_vm(name, ram, vcpus, disk_gb, seed_iso, os_iso=DEFAULT_ISO):
    """Lancer une VM de façon sûre avec log et contrôle de concurrence"""

    if not os.path.exists(os_iso):
        raise RuntimeError(f"ISO OS introuvable: {os_iso}")

    disk_arg = f"size={disk_gb}"
    os_variant = "ubuntu22.04"  # ou detection automatique

    cmd = [
        "virt-install",
        "--name", name,
        "--vcpus", str(vcpus),
        "--memory", str(ram),
        "--disk", disk_arg,
        "--cdrom", seed_iso,
        "--os-variant", os_variant,
        "--network", "network=default",
        "--graphics", "none",
        "--noautoconsole",
        "--wait", "0"
    ]

    # blocage si requête simultanée
    with vm_lock:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            if proc.returncode != 0:
                raise RuntimeError(f"virt-install failed:\n{proc.stderr}")
        except Exception as e:
            raise RuntimeError(str(e))


############################################################
# ATTENTE IP (robuste)
############################################################

def wait_for_ip(name, timeout=180):
    """Attend l'IP via qemu-agent ou DHCP lease"""
    conn = get_conn()
    if not conn:
        return None

    start = time.time()

    while time.time() - start < timeout:
        try:
            dom = conn.lookupByName(name)
        except:
            time.sleep(1)
            continue

        if dom.isActive():
            # qemu-agent
            try:
                ifaces = dom.interfaceAddresses(
                    libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_AGENT, 0
                )
                for iface in ifaces.values():
                    for addr in iface.get("addrs", []):
                        if addr["type"] == libvirt.VIR_IP_ADDR_TYPE_IPV4:
                            return addr["addr"]
            except:
                pass

            # DHCP fallback
            try:
                ifaces = dom.interfaceAddresses(
                    libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_LEASE, 0
                )
                for iface in ifaces.values():
                    for addr in iface.get("addrs", []):
                        if addr["type"] == libvirt.VIR_IP_ADDR_TYPE_IPV4:
                            return addr["addr"]
            except:
                pass

        time.sleep(2)

    return None


############################################################
# ROUTES FLASK
############################################################

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/deploy", methods=["GET", "POST"])
def deploy():
    if request.method == "POST":

        hostname = request.form.get("hostname")
        username = request.form.get("username")
        auth_type = request.form.get("auth_type")
        password = request.form.get("password") if auth_type == "password" else None
        ssh_key = request.form.get("ssh_key") if auth_type == "ssh" else None

        ram = int(request.form.get("ram", 2048))
        vcpus = int(request.form.get("vcpus", 2))
        disk = int(request.form.get("disk", 10))

        if not hostname:
            flash("Hostname obligatoire", "error")
            return redirect(url_for("deploy"))

        # cloud-init
        try:
            iso_path = create_cloud_init_iso(hostname, username, password, ssh_key)
        except Exception as e:
            flash(str(e), "error")
            return redirect(url_for("deploy"))

        # création VM
        try:
            launch_vm(hostname, ram, vcpus, disk, iso_path)
        except Exception as e:
            flash(str(e), "error")
            return redirect(url_for("deploy"))

        return redirect(url_for("status", name=hostname))

    return render_template("deploy.html")


@app.route("/status/<name>")
def status(name):
    return render_template("status.html", vm_name=name)


@app.route("/api/status/<name>")
def api_status(name):
    conn = get_conn()
    if not conn:
        return jsonify({"error": "libvirt error"}), 500

    try:
        dom = conn.lookupByName(name)
    except:
        return jsonify({"error": "VM not found"}), 404

    ip = wait_for_ip(name, timeout=5)

    return jsonify({
        "active": bool(dom.isActive()),
        "ip": ip
    })


@app.route("/monitor")
def monitor():
    return render_template("monitor.html")


@app.route("/api/vms")
def api_vms():
    conn = get_conn()
    if not conn:
        return jsonify({"error": "libvirt error"}), 500

    vms = []
    for dom in conn.listAllDomains():
        info = dom.info()
        vms.append({
            "name": dom.name(),
            "active": bool(dom.isActive()),
            "vcpus": info[3],
            "mem_kb": info[1]
        })

    return jsonify(vms)


############################################################
# RUN
############################################################

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)

