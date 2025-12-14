# MiniCloud IaaS – Projet INF4107

MiniCloud est une **plateforme IaaS pédagogique** permettant de **déployer, gérer et superviser des machines virtuelles KVM** à travers une interface web simple.

Ce projet a été réalisé dans le cadre du cours **INF4107 (Master 1)** et vise à illustrer concrètement les concepts de **virtualisation, cloud computing et supervision**.

---

## Objectifs pédagogiques

* Comprendre le fonctionnement d’un **mini cloud IaaS**
* Automatiser le **déploiement de VM KVM** avec *cloud-init*
* Mettre en place une **interface web**
* Superviser les ressources (**CPU / Mémoire**)
* Appliquer les **bonnes pratiques Git & DevOps**

---

## Architecture générale

```text
Utilisateur
   │
   ▼
Interface Web (Flask)
   │
   ├── Déploiement VM (cloud-init)
   ├── Monitoring (libvirt)
   └── API REST
   │
   ▼
Hyperviseur KVM (libvirt)
   │
   ▼
Machines Virtuelles
```

---

## Fonctionnalités

### Déploiement de VM

* Création de VM KVM via formulaire web
* Configuration dynamique :

  * hostname
  * utilisateur
  * mot de passe **ou** clé SSH
  * RAM / vCPU / disque
* Initialisation automatique via **cloud-init**

### Monitoring

* Liste des machines virtuelles
* État des VM (running / stopped)
* Métriques en temps réel :

  * CPU
  * Mémoire
* Visualisation graphique (Chart.js)

### Interface utilisateur

* UI unifiée et moderne
* **Mode clair / sombre** (toggle)
* Navigation simple et intuitive

---

## Technologies utilisées

| Domaine        | Technologies            |
| -------------- | ----------------------- |
| Backend        | Python, Flask           |
| Virtualisation | KVM, libvirt            |
| Frontend       | HTML5, CSS3, JavaScript |
| Graphiques     | Chart.js                |
| Automatisation | cloud-init              |
| Outils         | Git, GitHub             |

---

##  Structure du projet

```text
minicloud/
├── app.py
├── static/
│   └── style.css
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── deploy.html
│   ├── monitor.html
│   └── status.html
├── .gitignore
└── README.md
```

---

## Lancer le projet

### Prérequis

* Linux (Ubuntu recommandé)
* Python 3.9+
* KVM + libvirt installés

### Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install flask libvirt-python
```

### Exécution

```bash
python3 app.py
```

Puis ouvrir :

```
http://127.0.0.1:5000
```

---

##  Sécurité & bonnes pratiques

* Environnements virtuels ignorés (`.gitignore`)
* Aucune clé ou secret stocké dans le repo
* Séparation claire :

  * code
  * templates
  * ressources statiques

---

##  Contexte académique

Projet réalisé dans le cadre du **Master 1 Informatique**, cours **INF4107**.

Objectif : mettre en pratique les notions de **cloud computing, virtualisation et supervision système**.

---


