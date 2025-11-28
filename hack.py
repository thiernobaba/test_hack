"""
Plateforme de Publication d'Annonces - Publication INSTANTANÉE
Accessible via Web ET Téléphone (IVR en wolof)

L'utilisateur appelle → tape des chiffres → publication AUTOMATIQUE !
"""

from flask import Flask, request, jsonify, render_template_string
from twilio.twiml.voice_response import VoiceResponse, Gather
from twilio.rest import Client
import os
from datetime import datetime
import sqlite3

app = Flask(__name__)

# Configuration Twilio
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', 'votre_sid_ici')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', 'votre_token_ici')
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER', '+221...')

try:
    twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
except:
    twilio_client = None
    print("⚠️ Twilio non configuré - mode développement")

# URLs de vos enregistrements audio EN WOLOF
# TODO: Remplacer par vos vraies URLs après avoir enregistré
AUDIO_WOLOF = {
    # "Bu bëgga jaaye, taxal 1. Bu bëgga lokko, taxal 2. Bu bëgga sërvisu, taxal 3."
    'menu_principal': 'https://api.twilio.com/path/to/menu_principal_wolof.mp3',
    
    # "Agriculture taxal 1, commerce taxal 2, ndimbal taxal 3, yeneen taxal 4."
    'categories': 'https://api.twilio.com/path/to/categories_wolof.mp3',
    
    # "Ndox bip bi, wax sa message. Bi nga jeexe taxal carré."
    'enregistrer': 'https://api.twilio.com/path/to/enregistrer_wolof.mp3',
    
    # "Jërejëf. Sa annonce publier na ci yoon-yoon. Mangi toog."
    'confirmation': 'https://api.twilio.com/path/to/confirmation_wolof.mp3',
    
    # "Choy mooy dara. Taxal tuuti."
    'erreur': 'https://api.twilio.com/path/to/erreur_wolof.mp3'
}

# Mapping des chiffres vers les catégories
CATEGORIES_MAPPING = {
    '1': {'type': 'vendre', 'label': 'Vendre'},
    '2': {'type': 'louer', 'label': 'Louer'},
    '3': {'type': 'service', 'label': 'Service'}
}

SOUS_CATEGORIES_MAPPING = {
    '1': {'type': 'agriculture', 'label': 'Agriculture'},
    '2': {'type': 'commerce', 'label': 'Commerce'},
    '3': {'type': 'maison', 'label': 'Maison/Immobilier'},
    '4': {'type': 'autre', 'label': 'Autre'}
}

# ============================================
# BASE DE DONNÉES
# ============================================

def init_db():
    """Initialiser la base de données"""
    conn = sqlite3.connect('annonces.db')
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS annonces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titre TEXT,
            description TEXT,
            categorie TEXT,
            categorie_label TEXT,
            sous_categorie TEXT,
            sous_categorie_label TEXT,
            telephone TEXT,
            audio_url TEXT,
            source TEXT,
            date_publication TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def get_db():
    """Connexion à la base de données"""
    conn = sqlite3.connect('annonces.db')
    conn.row_factory = sqlite3.Row
    return conn

init_db()

# ============================================
# API WEB - Pour utilisateurs avec Internet
# ============================================

@app.route('/')
def index():
    """Page d'accueil"""
    return render_template_string(FRONTEND_HTML)

@app.route('/api/annonces', methods=['GET'])
def get_annonces():
    """Récupérer toutes les annonces (publication instantanée)"""
    categorie = request.args.get('categorie')
    
    conn = get_db()
    
    if categorie:
        annonces = conn.execute(
            'SELECT * FROM annonces WHERE categorie = ? ORDER BY date_publication DESC LIMIT 50',
            (categorie,)
        ).fetchall()
    else:
        annonces = conn.execute(
            'SELECT * FROM annonces ORDER BY date_publication DESC LIMIT 100'
        ).fetchall()
    
    conn.close()
    
    return jsonify({
        'success': True,
        'total': len(annonces),
        'annonces': [dict(a) for a in annonces]
    })

@app.route('/api/annonces/publier', methods=['POST'])
def publier_annonce_web():
    """Publier une annonce depuis le web - INSTANTANÉ"""
    data = request.json
    
    conn = get_db()
    c = conn.cursor()
    
    cat_info = CATEGORIES_MAPPING.get(str(data.get('categorie_code', '')))
    subcat_info = SOUS_CATEGORIES_MAPPING.get(str(data.get('sous_categorie_code', '')))
    
    c.execute('''
        INSERT INTO annonces (
            titre, description, categorie, categorie_label,
            sous_categorie, sous_categorie_label, telephone, source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 'web')
    ''', (
        data.get('titre'),
        data.get('description'),
        cat_info['type'] if cat_info else data.get('categorie'),
        cat_info['label'] if cat_info else data.get('categorie'),
        subcat_info['type'] if subcat_info else data.get('sous_categorie'),
        subcat_info['label'] if subcat_info else data.get('sous_categorie'),
        data.get('telephone')
    ))
    
    annonce_id = c.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': '✅ Annonce publiée instantanément !',
        'annonce_id': annonce_id
    })

@app.route('/api/annonces/<int:annonce_id>', methods=['DELETE'])
def supprimer_annonce(annonce_id):
    """Supprimer une annonce"""
    conn = get_db()
    conn.execute('DELETE FROM annonces WHERE id = ?', (annonce_id,))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

# ============================================
# IVR TWILIO - Publication INSTANTANÉE par téléphone
# ============================================

@app.route('/ivr/bienvenue', methods=['POST'])
def ivr_bienvenue():
    """
    Point d'entrée IVR en WOLOF
    Message: "Bu bëgga jaaye, taxal 1. Bu bëgga lokko, taxal 2. Bu bëgga sërvisu, taxal 3."
    """
    response = VoiceResponse()
    
    gather = Gather(
        num_digits=1,
        action='/ivr/categorie',
        method='POST',
        timeout=10
    )
    
    # Version avec audio wolof (si vous l'avez enregistré)
    # gather.play(AUDIO_WOLOF['menu_principal'])
    
    # Version TEXT (temporaire - à remplacer par audio wolof)
    gather.say(
        "Pour vendre, tapez 1. Pour louer, tapez 2. Pour un service, tapez 3.",
        language='fr-FR',
        voice='Polly.Celine'
    )
    
    response.append(gather)
    response.redirect('/ivr/bienvenue')
    
    return str(response)

@app.route('/ivr/categorie', methods=['POST'])
def ivr_categorie():
    """Traiter le choix de catégorie principale"""
    response = VoiceResponse()
    choix = request.form.get('Digits')
    
    if choix in CATEGORIES_MAPPING:
        categorie = CATEGORIES_MAPPING[choix]['type']
        
        # Demander la sous-catégorie
        gather = Gather(
            num_digits=1,
            action=f'/ivr/enregistrer?cat={choix}',
            method='POST',
            timeout=10
        )
        
        # Audio wolof: "Agriculture taxal 1, commerce taxal 2, ndimbal taxal 3, yeneen taxal 4"
        # gather.play(AUDIO_WOLOF['categories'])
        
        gather.say(
            "Tapez 1 pour agriculture, 2 pour commerce, 3 pour maison, 4 pour autre.",
            language='fr-FR',
            voice='Polly.Celine'
        )
        
        response.append(gather)
        response.redirect(f'/ivr/enregistrer?cat={choix}')
    else:
        # Erreur - rejouer le menu
        # response.play(AUDIO_WOLOF['erreur'])
        response.say("Choix invalide.", language='fr-FR')
        response.redirect('/ivr/bienvenue')
    
    return str(response)

@app.route('/ivr/enregistrer', methods=['POST'])
def ivr_enregistrer():
    """Demander l'enregistrement du message"""
    response = VoiceResponse()
    
    categorie_code = request.args.get('cat')
    sous_categorie_code = request.form.get('Digits')
    
    if sous_categorie_code not in SOUS_CATEGORIES_MAPPING:
        response.say("Choix invalide.", language='fr-FR')
        response.redirect(f'/ivr/categorie')
        return str(response)
    
    # Message en wolof: "Ndox bip bi, wax sa message. Bi nga jeexe taxal carré"
    # response.play(AUDIO_WOLOF['enregistrer'])
    
    response.say(
        "Après le bip, décrivez votre annonce. Appuyez sur dièse pour terminer.",
        language='fr-FR',
        voice='Polly.Celine'
    )
    
    # Enregistrer le message vocal
    response.record(
        max_length=120,  # 2 minutes maximum
        timeout=5,
        finish_on_key='#',
        action=f'/ivr/publier?cat={categorie_code}&subcat={sous_categorie_code}',
        method='POST',
        play_beep=True,
        transcribe=False
    )
    
    return str(response)

@app.route('/ivr/publier', methods=['POST'])
def ivr_publier():
    """
    PUBLICATION INSTANTANÉE - Pas de modération !
    L'annonce apparaît immédiatement sur le site
    """
    response = VoiceResponse()
    
    # Récupérer les données
    categorie_code = request.args.get('cat')
    sous_categorie_code = request.args.get('subcat')
    recording_url = request.form.get('RecordingUrl')
    telephone = request.form.get('From')
    call_sid = request.form.get('CallSid')
    
    # Obtenir les labels
    cat_info = CATEGORIES_MAPPING.get(categorie_code)
    subcat_info = SOUS_CATEGORIES_MAPPING.get(sous_categorie_code)
    
    if not cat_info or not subcat_info:
        response.say("Erreur. Veuillez réessayer.", language='fr-FR')
        response.redirect('/ivr/bienvenue')
        return str(response)
    
    # Créer un titre automatique
    titre = f"{cat_info['label']} - {subcat_info['label']}"
    
    # PUBLIER IMMÉDIATEMENT dans la base de données
    conn = get_db()
    c = conn.cursor()
    c.execute('''
        INSERT INTO annonces (
            titre, description, categorie, categorie_label,
            sous_categorie, sous_categorie_label,
            telephone, audio_url, source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'telephone')
    ''', (
        titre,
        "Annonce vocale - écouter l'audio",
        cat_info['type'],
        cat_info['label'],
        subcat_info['type'],
        subcat_info['label'],
        telephone,
        recording_url
    ))
    
    annonce_id = c.lastrowid
    conn.commit()
    conn.close()
    
    print(f"✅ ANNONCE #{annonce_id} PUBLIÉE INSTANTANÉMENT !")
    print(f"   Catégorie: {cat_info['label']} > {subcat_info['label']}")
    print(f"   Téléphone: {telephone}")
    print(f"   Audio: {recording_url}")
    
    # Message de confirmation en wolof
    # response.play(AUDIO_WOLOF['confirmation'])
    
    response.say(
        f"Merci. Votre annonce numéro {annonce_id} est maintenant publiée. Au revoir.",
        language='fr-FR',
        voice='Polly.Celine'
    )
    
    response.hangup()
    
    # Envoyer un SMS de confirmation (optionnel)
    if twilio_client:
        try:
            twilio_client.messages.create(
                body=f"✅ Votre annonce #{annonce_id} ({cat_info['label']} > {subcat_info['label']}) est maintenant en ligne ! Voir sur: http://votre-site.com",
                from_=TWILIO_PHONE_NUMBER,
                to=telephone
            )
        except Exception as e:
            print(f"⚠️ Erreur SMS: {e}")
    
    return str(response)

# ============================================
# STATISTIQUES
# ============================================

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Statistiques de la plateforme"""
    conn = get_db()
    
    # Total annonces
    total = conn.execute('SELECT COUNT(*) as count FROM annonces').fetchone()['count']
    
    # Par source
    par_source = conn.execute('''
        SELECT source, COUNT(*) as count 
        FROM annonces 
        GROUP BY source
    ''').fetchall()
    
    # Par catégorie
    par_categorie = conn.execute('''
        SELECT categorie_label, COUNT(*) as count 
        FROM annonces 
        GROUP BY categorie_label
    ''').fetchall()
    
    # Dernières 24h
    dernieres_24h = conn.execute('''
        SELECT COUNT(*) as count 
        FROM annonces 
        WHERE date_publication >= datetime('now', '-1 day')
    ''').fetchone()['count']
    
    conn.close()
    
    return jsonify({
        'total': total,
        'dernieres_24h': dernieres_24h,
        'par_source': [dict(r) for r in par_source],
        'par_categorie': [dict(r) for r in par_categorie]
    })

# ============================================
# TEMPLATES HTML
# ============================================

FRONTEND_HTML = '''
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Plateforme d'Annonces</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        
        .header {
            background: white;
            padding: 40px;
            border-radius: 20px;
            margin-bottom: 30px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .header h1 { 
            color: #667eea; 
            font-size: 3em; 
            margin-bottom: 10px;
        }
        .header p { color: #666; font-size: 1.2em; }
        
        .phone-banner {
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            color: white;
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 30px;
            text-align: center;
            box-shadow: 0 5px 20px rgba(0,0,0,0.2);
        }
        .phone-banner h2 { 
            font-size: 2em; 
            margin-bottom: 15px;
        }
        .phone-number {
            font-size: 2.5em;
            font-weight: bold;
            background: rgba(255,255,255,0.2);
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
        }
        
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 15px;
            text-align: center;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        .stat-card h3 { 
            color: #667eea; 
            font-size: 2.5em; 
            margin-bottom: 10px;
        }
        .stat-card p { color: #666; }
        
        .filters {
            background: white;
            padding: 20px;
            border-radius: 15px;
            margin-bottom: 20px;
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            align-items: center;
        }
        .filters button {
            padding: 12px 25px;
            border: 2px solid #667eea;
            background: white;
            color: #667eea;
            border-radius: 25px;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
        }
        .filters button:hover,
        .filters button.active {
            background: #667eea;
            color: white;
        }
        
        .annonces-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
            gap: 20px;
        }
        
        .annonce {
            background: white;
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            transition: transform 0.3s;
        }
        .annonce:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 25px rgba(0,0,0,0.15);
        }
        
        .badge {
            display: inline-block;
            padding: 6px 15px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
            margin-right: 8px;
            margin-bottom: 10px;
        }
        .badge-vendre { background: #28a745; color: white; }
        .badge-louer { background: #17a2b8; color: white; }
        .badge-service { background: #ffc107; color: #333; }
        .badge-telephone { background: #6c757d; color: white; }
        .badge-web { background: #007bff; color: white; }
        
        .annonce h3 {
            color: #333;
            margin: 15px 0;
            font-size: 1.3em;
        }
        
        .annonce-meta {
            color: #666;
            font-size: 0.9em;
            margin: 10px 0;
        }
        
        audio {
            width: 100%;
            margin: 15px 0;
            height: 40px;
        }
        
        .contact {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 10px;
            margin-top: 15px;
        }
        .contact strong { color: #667eea; }
        
        .empty-state {
            text-align: center;
            padding: 60px;
            background: white;
            border-radius: 15px;
            color: #999;
        }
        .empty-state h3 { font-size: 2em; margin-bottom: 10px; }
        
        @media (max-width: 768px) {
            .annonces-grid {
                grid-template-columns: 1fr;
            }
            .header h1 { font-size: 2em; }
            .phone-number { font-size: 1.8em; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📢 Plateforme d'Annonces</h1>
            <p>Publication instantanée et gratuite</p>
        </div>

        <div class="phone-banner">
            <h2>📞 Pas d'internet ? Pas de problème !</h2>
            <p>Appelez notre service vocal pour publier instantanément</p>
            <div class="phone-number">+221 XX XXX XX XX</div>
            <p>🎯 Suivez les instructions en wolof • ✅ Publication immédiate</p>
        </div>

        <div class="stats">
            <div class="stat-card">
                <h3 id="stat-total">0</h3>
                <p>Annonces publiées</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-24h">0</h3>
                <p>Dernières 24h</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-tel">0</h3>
                <p>Via téléphone</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-web">0</h3>
                <p>Via web</p>
            </div>
        </div>

        <div class="filters">
            <strong>Filtrer :</strong>
            <button class="active" onclick="filtrer('tous')">Toutes</button>
            <button onclick="filtrer('vendre')">🛒 Vendre</button>
            <button onclick="filtrer('louer')">🏠 Louer</button>
            <button onclick="filtrer('service')">🔧 Services</button>
        </div>

        <div class="annonces-grid" id="annonces"></div>
    </div>

    <script>
        let toutesAnnonces = [];
        let filtreActif = 'tous';

        // Charger les statistiques
        async function chargerStats() {
            try {
                const r = await fetch('/api/stats');
                const data = await r.json();
                
                document.getElementById('stat-total').textContent = data.total;
                document.getElementById('stat-24h').textContent = data.dernieres_24h;
                
                const parSource = {};
                data.par_source.forEach(s => parSource[s.source] = s.count);
                
                document.getElementById('stat-tel').textContent = parSource.telephone || 0;
                document.getElementById('stat-web').textContent = parSource.web || 0;
            } catch (e) {
                console.error('Erreur stats:', e);
            }
        }

        // Charger les annonces
        async function chargerAnnonces() {
            try {
                const r = await fetch('/api/annonces');
                const data = await r.json();
                toutesAnnonces = data.annonces;
                afficherAnnonces();
            } catch (e) {
                console.error('Erreur annonces:', e);
            }
        }

        // Filtrer les annonces
        function filtrer(type) {
            filtreActif = type;
            
            // Mise à jour UI boutons
            document.querySelectorAll('.filters button').forEach(b => {
                b.classList.remove('active');
            });
            event.target.classList.add('active');
            
            afficherAnnonces();
        }

        // Afficher les annonces
        function afficherAnnonces() {
            const container = document.getElementById('annonces');
            
            let annonces = toutesAnnonces;
            if (filtreActif !== 'tous') {
                annonces = toutesAnnonces.filter(a => a.categorie === filtreActif);
            }
            
            if (annonces.length === 0) {
                container.innerHTML = `
                    <div class="empty-state" style="grid-column: 1/-1">
                        <h3>📭</h3>
                        <p>Aucune annonce pour le moment</p>
                    </div>
                `;
                return;
            }
            
            container.innerHTML = annonces.map(a => {
                const date = new Date(a.date_publication);
                const dateStr = date.toLocaleDateString('fr-FR', {
                    day: 'numeric',
                    month: 'long',
                    year: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit'
                });
                
                return `
                    <div class="annonce">
                        <div>
                            <span class="badge badge-${a.categorie}">${a.categorie_label}</span>
                            <span class="badge badge-${a.source}">${a.source === 'telephone' ? '📞 Téléphone' : '💻 Web'}</span>
                        </div>
                        
                        <h3>${a.titre}</h3>
                        
                        <div class="annonce-meta">
                            📂 ${a.sous_categorie_label}<br>
                            📅 ${dateStr}
                        </div>
                        
                        ${a.description ? `<p>${a.description}</p>` : ''}
                        
                        ${a.audio_url ? `
                            <audio controls>
                                <source src="${a.audio_url}" type="audio/mpeg">
                            </audio>
                        ` : ''}
                        
                        <div class="contact">
                            <strong>📱 Contact:</strong> ${a.telephone}
                        </div>
                    </div>
                `;
            }).join('');
        }

        // Auto-refresh
        chargerStats();
        chargerAnnonces();
        setInterval(() => {
            chargerStats();
            chargerAnnonces();
        }, 15000); // Refresh toutes les 15 secondes
    </script>
</body>
</html>
'''

# ============================================
# LANCEMENT
# ============================================

if __name__ == '__main__':
    print("=" * 70)
    print("🚀 PLATEFORME D'ANNONCES - PUBLICATION INSTANTANÉE")
    print("=" * 70)
    print()
    print("✅ AUCUNE MODÉRATION - Les annonces sont publiées immédiatement !")
    print()
    print("📱 Site web:           http://localhost:5000")
    print("📞 Webhook IVR:        http://votre-url.com/ivr/bienvenue")
    print("📊 Stats:              http://localhost:5000/api/stats")
    print()
    print("🎯 Flux téléphone:")
    print("   1. L'utilisateur appelle")
    print("   2. Il tape des chiffres (catégorie + sous-catégorie)")
    print("   3. Il enregistre son message vocal")
    print("   4. ✅ PUBLICATION INSTANTANÉE sur le site !")
    print()
    print("=" * 70)
    
    app.run(debug=True, port=5000, host='0.0.0.0')