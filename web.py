"""
Hotel del Centro - Sitio Web Público
Archivo principal con Flask
"""
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from pymongo import MongoClient
from datetime import datetime, timedelta
from bson import ObjectId
import os

# =====================================================
# CONFIGURACIÓN
# =====================================================
app = Flask(__name__)
print(f"LEYENDO PLANTILLAS DESDE: {app.template_folder}")
app.secret_key = "hotel_del_centro_secret_key_2026"

# =====================================================
# CARPETA DE FOTOS (dentro de static/)
# =====================================================
CARPETA_FOTOS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "static", "fotos_habitaciones"
)

print("=" * 60)
print("[DEBUG] Carpeta de fotos:")
print(f"  -> {CARPETA_FOTOS}")
print(f"  -> ¿Existe? {os.path.exists(CARPETA_FOTOS)}")
print("=" * 60)

# =====================================================
# CONEXIÓN A MONGODB
# =====================================================
try:
    client = MongoClient(
        "mongodb+srv://lizethusuario57_db_user:HotelCentro2026@cluster0.gcnttfn.mongodb.net/HotelDelCentro?retryWrites=true&w=majority",
        serverSelectionTimeoutMS=5000,
        connect=False
    )
    #client.server_info()  
    db = client.HotelDelCentro
    print("[OK] Conectado a MongoDB")
except Exception as e:
    print(f"[ERROR] MongoDB: {e}")
    exit(1)

# Colecciones
tipos_habitacion_col = db.tipos_habitacion
huespedes_col = db.huespedes
reservas_online_col = db.reservas_online
limpieza_col = db.limpieza_habitaciones


# =====================================================
# HELPERS
# =====================================================
def obtener_ruta_foto(numero, edificio):
    """
    Devuelve la URL relativa de la foto (dentro de static/).
    Retorna algo como: 'fotos_habitaciones/nuevo/101.jpg'
    """
    try:
        if not numero or not edificio:
            return None
        
        edificio_folder = edificio.lower()
        archivo = f"{numero}.jpg"
        
        ruta_absoluta = os.path.join(CARPETA_FOTOS, edificio_folder, archivo)
        
        if os.path.exists(ruta_absoluta):
            return f"fotos_habitaciones/{edificio_folder}/{archivo}"
        
        # Probar otras extensiones
        for ext in ['.jpeg', '.png', '.JPG', '.JPEG', '.PNG']:
            ruta_alt = ruta_absoluta.replace('.jpg', ext)
            if os.path.exists(ruta_alt):
                return f"fotos_habitaciones/{edificio_folder}/{numero}{ext}"
        
        return None
    except Exception as ex:
        print(f"[ERROR] Ruta foto hab {numero}: {ex}")
        return None


def obtener_portada_edificio(edificio):
    """Devuelve la URL de la portada del edificio (dentro de static/)."""
    try:
        if not edificio:
            return None
        
        edificio_folder = edificio.lower()
        archivo = f"portada_{edificio_folder}.jpg"
        
        ruta_absoluta = os.path.join(CARPETA_FOTOS, "portadas", archivo)
        
        if os.path.exists(ruta_absoluta):
            return f"fotos_habitaciones/portadas/{archivo}"
        
        for ext in ['.jpeg', '.png', '.JPG', '.JPEG', '.PNG']:
            ruta_alt = ruta_absoluta.replace('.jpg', ext)
            if os.path.exists(ruta_alt):
                return f"fotos_habitaciones/portadas/portada_{edificio_folder}{ext}"
        
        return None
    except Exception as ex:
        print(f"[ERROR] Portada {edificio}: {ex}")
        return None


def obtener_estado_habitacion(numero_hab):
    """
    Devuelve el estado de una habitación:
    'libre', 'ocupada', 'salida_pendiente', 'en_limpieza',
    'mantenimiento', 'reservada_hoy'
    """
    try:
        # 1. Mantenimiento
        hab = tipos_habitacion_col.find_one({"numero": str(numero_hab)})
        if hab and hab.get("mantenimiento"):
            return "mantenimiento"

        # 2. Limpieza
        en_limpieza = limpieza_col.find_one({
            "numero_habitacion": str(numero_hab),
            "estado": "limpiando"
        })
        if en_limpieza:
            return "en_limpieza"

        # 3. Huésped activo hoy
        hoy = datetime.now().date()
        # Ignorar cancelados/finalizados/no_presentados
        for h in huespedes_col.find({'estado_registro': {'$nin': ['cancelado', 'finalizado', 'no_presentado']}}):
            try:
                f_ini = datetime.strptime(h.get('fecha_entrada', ''), '%Y-%m-%d').date()
                f_fin = datetime.strptime(h.get('fecha_salida', ''), '%Y-%m-%d').date()
                
                if f_fin < hoy:
                    continue
                
                if f_ini <= hoy <= f_fin:
                    habs = h.get('habitaciones', [])
                    for hb in habs:
                        if str(hb.get('numero', '')) == str(numero_hab):
                            if f_fin == hoy:
                                return "salida_pendiente"
                            return "ocupada"
                    if not habs and h.get('numero_habitacion'):
                        if str(h.get('numero_habitacion')) == str(numero_hab):
                            if f_fin == hoy:
                                return "salida_pendiente"
                            return "ocupada"
            except Exception:
                continue

        # 4. Reserva para hoy
        hoy_str = hoy.strftime('%Y-%m-%d')
        for h in huespedes_col.find({'estado_registro': 'reserva'}):
            try:
                if h.get('fecha_entrada', '') == hoy_str:
                    habs = h.get('habitaciones', [])
                    for hb in habs:
                        if str(hb.get('numero', '')) == str(numero_hab):
                            return "reservada_hoy"
                    if not habs and h.get('numero_habitacion'):
                        if str(h.get('numero_habitacion')) == str(numero_hab):
                            return "reservada_hoy"
            except Exception:
                continue

        return "libre"
    except Exception as ex:
        print(f"[ERROR] Estado hab: {ex}")
        return "libre"


def obtener_todas_las_habitaciones():
    """Devuelve todas las habitaciones con su estado actual y foto."""
    try:
        habitaciones = list(tipos_habitacion_col.find({}).sort([
            ("edificio", 1),
            ("piso", 1),
            ("numero", 1)
        ]))
        
        for hab in habitaciones:
            hab['_id'] = str(hab['_id'])
            hab['estado'] = obtener_estado_habitacion(hab.get('numero', ''))
            hab['disponible'] = hab['estado'] == 'libre'
            # NUEVO: añadir la ruta de la foto
            hab['foto'] = obtener_ruta_foto(
                hab.get('numero', ''),
                hab.get('edificio', '')
            )
        
        return habitaciones
    except Exception as ex:
        print(f"[ERROR] Habitaciones: {ex}")
        return []


def guardar_reserva_online(datos):
    """Guarda una solicitud de reserva en la BD."""
    try:
        fecha = datetime.now()
        ref = f"HOTEL-{fecha.strftime('%Y%m%d')}-{fecha.strftime('%H%M%S')}"
        
        reserva = {
            'numero_referencia': ref,
            'nombre': datos.get('nombre', '').strip(),
            'documento': datos.get('documento', '').strip(),
            'email': datos.get('email', '').strip(),
            'telefono': datos.get('telefono', '').strip(),
            'habitacion_numero': datos.get('habitacion', '').strip(),
            'fecha_entrada': datos.get('fecha_entrada', ''),
            'fecha_salida': datos.get('fecha_salida', ''),
            'num_personas': datos.get('num_personas', 1),
            'hora_llegada': datos.get('hora_llegada', '14:00'),
            'comentarios': datos.get('comentarios', '').strip(),
            'estado': 'pendiente',
            'fecha_solicitud': fecha.strftime('%Y-%m-%d %H:%M:%S'),
        }
        
        resultado = reservas_online_col.insert_one(reserva)
        return ref, str(resultado.inserted_id)
    except Exception as ex:
        print(f"[ERROR] Guardar reserva: {ex}")
        return None, None


# =====================================================
# RUTAS (PÁGINAS)
# =====================================================
@app.route('/')
def index():
    """Página de inicio."""
    habitaciones = obtener_todas_las_habitaciones()
    
    total_habitaciones = len(habitaciones)
    disponibles = sum(1 for h in habitaciones if h['disponible'])
    destacadas = [h for h in habitaciones if h['disponible']][:6]
    
    return render_template(
        'index.html',
        total_habitaciones=total_habitaciones,
        disponibles=disponibles,
        destacadas=destacadas,
    )


@app.route('/habitaciones')
def habitaciones():
    """Página de todas las habitaciones."""
    todas = obtener_todas_las_habitaciones()
    
    edificio = request.args.get('edificio', 'Todos')
    estado = request.args.get('estado', 'Todos')
    
    if edificio != 'Todos':
        todas = [h for h in todas if h.get('edificio') == edificio]
    if estado != 'Todos':
        todas = [h for h in todas if h.get('estado') == estado]
    
    total = len(todas)
    libres = sum(1 for h in todas if h['estado'] == 'libre')
    ocupadas = sum(1 for h in todas if h['estado'] in ['ocupada', 'salida_pendiente'])
    
    return render_template(
        'habitaciones.html',
        habitaciones=todas,
        total=total,
        libres=libres,
        ocupadas=ocupadas,
        edificio_filtro=edificio,
        estado_filtro=estado,
    )


@app.route('/reservar')
def reservar():
    """Página de reserva con formulario."""
    habitaciones_disponibles = [h for h in obtener_todas_las_habitaciones()
                                if h['disponible']]
    
    preseleccionada = request.args.get('hab', '')
    
    return render_template(
        'reservar.html',
        habitaciones=habitaciones_disponibles,
        preseleccionada=preseleccionada,
    )


@app.route('/guardar-reserva', methods=['POST'])
def guardar_reserva():
    """Procesa el formulario de reserva y redirige a WhatsApp."""
    try:
        datos = {
            'nombre': request.form.get('nombre', ''),
            'documento': request.form.get('documento', ''),
            'email': request.form.get('email', ''),
            'telefono': request.form.get('telefono', ''),
            'habitacion': request.form.get('habitacion', ''),
            'fecha_entrada': request.form.get('fecha_entrada', ''),
            'fecha_salida': request.form.get('fecha_salida', ''),
            'num_personas': request.form.get('num_personas', 1),
            'hora_llegada': request.form.get('hora_llegada', '14:00'),
            'comentarios': request.form.get('comentarios', ''),
        }
        
        if not all([datos['nombre'], datos['documento'], datos['email'],
                    datos['telefono'], datos['habitacion'],
                    datos['fecha_entrada'], datos['fecha_salida']]):
            flash('Por favor complete todos los campos obligatorios', 'error')
            return redirect(url_for('reservar'))
        
        ref, reserva_id = guardar_reserva_online(datos)
        
        if ref:
            return redirect(url_for('gracias', ref=ref))
        else:
            flash('Error al procesar su reserva. Intente de nuevo.', 'error')
            return redirect(url_for('reservar'))
    except Exception as ex:
        print(f"[ERROR] Guardar reserva: {ex}")
        flash('Error inesperado', 'error')
        return redirect(url_for('reservar'))


@app.route('/gracias')
def gracias():
    """Página de agradecimiento con mensaje de WhatsApp pre-armado."""
    referencia = request.args.get('ref', '')
    
    reserva = None
    mensaje_whatsapp = ""
    url_whatsapp = ""
    
    if referencia:
        try:
            reserva = reservas_online_col.find_one({'numero_referencia': referencia})
            
            if reserva:
                tipo_hab = tipos_habitacion_col.find_one({
                    'numero': str(reserva.get('habitacion_numero', ''))
                })
                
                try:
                    f_ini = datetime.strptime(reserva.get('fecha_entrada', ''), '%Y-%m-%d')
                    f_fin = datetime.strptime(reserva.get('fecha_salida', ''), '%Y-%m-%d')
                    dias = max(1, (f_fin - f_ini).days)
                except Exception:
                    dias = 1
                
                precio = tipo_hab.get('precio', 0) if tipo_hab else 0
                total = precio * dias
                anticipo = total * 0.5
                
                mensaje_whatsapp = f"""Hola, acabo de hacer una reserva en el *Hotel del Centro* 🏨

📋 *Referencia:* {referencia}
👤 *Nombre:* {reserva.get('nombre', '')}
📄 *Documento:* {reserva.get('documento', '')}
📞 *Teléfono:* {reserva.get('telefono', '')}
📧 *Email:* {reserva.get('email', '')}

🛏️ *Habitación:* #{reserva.get('habitacion_numero', '')} - {tipo_hab.get('tipo', 'N/A') if tipo_hab else ''}
🏢 *Ubicación:* {tipo_hab.get('edificio', '') if tipo_hab else ''} · Piso {tipo_hab.get('piso', '') if tipo_hab else ''}
📅 *Entrada:* {reserva.get('fecha_entrada', '')}
📅 *Salida:* {reserva.get('fecha_salida', '')}
🌙 *Días:* {dias}
👥 *Personas:* {reserva.get('num_personas', 1)}
🕐 *Hora llegada:* {reserva.get('hora_llegada', '14:00')}

💰 *Total estimado:* S/ {total:.2f}
💵 *Anticipo 50%:* S/ {anticipo:.2f}

📝 *Comentarios:* {reserva.get('comentarios', 'Sin comentarios')}

Quisiera confirmar mi reserva. ¡Gracias!"""
                
                import urllib.parse
                mensaje_codificado = urllib.parse.quote(mensaje_whatsapp)
                url_whatsapp = f"https://wa.me/525659909542?text={mensaje_codificado}"
                
        except Exception as ex:
            print(f"[ERROR] Preparando WhatsApp: {ex}")
    
    return render_template(
        'gracias.html',
        referencia=referencia,
        reserva=reserva,
        url_whatsapp=url_whatsapp,
        telefono_hotel="774 758 0024",
        email_hotel="hotel_del_centro@hotmail.com",
    )


@app.route('/cancelar-reserva/<referencia>')
def cancelar_reserva(referencia):
    """Cancela una reserva existente y libera la habitación."""
    try:
        reserva = reservas_online_col.find_one({'numero_referencia': referencia})
        
        if not reserva:
            flash('No se encontró la reserva especificada.', 'error')
            return redirect(url_for('index'))
        
        if reserva.get('estado') in ['cancelada', 'rechazada']:
            flash('Esta reserva ya fue cancelada o rechazada.', 'warning')
            return redirect(url_for('index'))
        
        reservas_online_col.update_one(
            {'_id': reserva['_id']},
            {'$set': {
                'estado': 'cancelada',
                'fecha_cancelacion': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }}
        )
        
        if reserva.get('estado') == 'aprobada' and reserva.get('huesped_id'):
            huesped_id = reserva.get('huesped_id')
            huespedes_col.delete_one({'_id': huesped_id})
        
        flash(f'Reserva {referencia} cancelada exitosamente. La habitación ha sido liberada.', 'success')
        return redirect(url_for('index'))
        
    except Exception as ex:
        print(f"[ERROR] Cancelar reserva: {ex}")
        flash('Error al cancelar la reserva. Intente de nuevo.', 'error')
        return redirect(url_for('index'))


@app.route('/contacto')
def contacto():
    """Página de contacto."""
    return render_template('contacto.html')


@app.route('/galeria')
def galeria():
    """Página de galería con fotos agrupadas por edificio."""
    habitaciones = obtener_todas_las_habitaciones()
    
    habitaciones_nuevo = [h for h in habitaciones if h.get('edificio') == 'Nuevo']
    habitaciones_viejo = [h for h in habitaciones if h.get('edificio') == 'Viejo']
    
    portada_nuevo = obtener_portada_edificio('Nuevo')
    portada_viejo = obtener_portada_edificio('Viejo')
    
    return render_template(
        'galeria.html',
        habitaciones_nuevo=habitaciones_nuevo,
        habitaciones_viejo=habitaciones_viejo,
        portada_nuevo=portada_nuevo,
        portada_viejo=portada_viejo,
    )


# =====================================================
# DEBUG: RUTA TEMPORAL PARA VERIFICAR FOTOS
# =====================================================
@app.route('/debug-fotos')
def debug_fotos():
    """Ruta para verificar que las fotos se encuentran correctamente."""
    resultado = {
        'carpeta_fotos': CARPETA_FOTOS,
        'existe_carpeta': os.path.exists(CARPETA_FOTOS),
        'nuevo': os.path.exists(os.path.join(CARPETA_FOTOS, "nuevo")),
        'viejo': os.path.exists(os.path.join(CARPETA_FOTOS, "viejo")),
        'portadas': os.path.exists(os.path.join(CARPETA_FOTOS, "portadas")),
        'foto_101': os.path.exists(os.path.join(CARPETA_FOTOS, "nuevo", "101.jpg")),
        'foto_1': os.path.exists(os.path.join(CARPETA_FOTOS, "viejo", "1.jpg")),
        'portada_nuevo': os.path.exists(os.path.join(CARPETA_FOTOS, "portadas", "portada_nuevo.jpg")),
        'portada_viejo': os.path.exists(os.path.join(CARPETA_FOTOS, "portadas", "portada_viejo.jpg")),
    }
    return resultado


# =====================================================
# EJECUCIÓN
# =====================================================
if __name__ == '__main__':
    print("=" * 60)
    print("HOTEL DEL CENTRO - Sitio Web Público")
    print("=" * 60)
    print("Servidor: http://localhost:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)