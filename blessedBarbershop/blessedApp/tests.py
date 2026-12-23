from django.test import TestCase, Client
from .models import *
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.urls import reverse
from datetime import date, time
from unittest.mock import patch



class TestModels(TestCase):

    # Prueba correcta para el modelo (tabla) Rol, en este caso se crea un rol de barbero 
    # y se verifica que se haya creado correctamente.
    def test_model_rol(self):
        rol_model = Rol.objects.create(
            rol = "Barbero"
        )
        self.assertEqual(str(rol_model), "Barbero")
        self.assertTrue(isinstance(rol_model, Rol))


    # Un rol sin nombre no es válido y debe rechazarse.
    def test_model_rol_rechaza_nombre_vacio(self):
        with self.assertRaises(ValidationError):
            Rol(rol="").full_clean()


# Se definen datos de prueba para testear el login de usuarios, en este caso creando un usuario test con rol de cliente y campos necesarios.
class TestLogin(TestCase):
    def setUp(self):
        self.rol = Rol.objects.create(rol="Cliente")
        self.usuario = Usuario.objects.create(
            usuario="testuser",
            correo="testuser@gmail.com",
            telefono=123456789,
            password=make_password("1234"),
            rol=self.rol
        )

    # Prueba correcta para el login de usuario, en este caso se intenta iniciar sesión con las credenciales correctas
    #  y se verifica que la sesión se haya iniciado correctamente.
    def test_login_exitoso(self):
        response = self.client.post(
            reverse("login"),
            {"usuario": "testuser", "password": "1234"},
            follow=True
        )
        session = self.client.session

        self.assertEqual(response.status_code, 200)

        self.assertIn("usuario_id", session)
        self.assertIn("usuario_nombre", session)
        self.assertIn("rol", session)


    # Con credenciales incorrectas no debe iniciarse la sesión: ni con un usuario
    # que no existe, ni con uno real y la contraseña equivocada.
    def test_login_fallido(self):
        for usuario, password in (("fallo", "fallo"), ("testuser", "fallo")):
            with self.subTest(usuario=usuario):
                response = self.client.post(
                    reverse("login"),
                    {"usuario": usuario, "password": password},
                    follow=True
                )
                self.assertRedirects(response, reverse("login"))
                self.assertContains(response, "Nombre de usuario o contraseña incorrectos.")
                self.assertNotIn("usuario_id", self.client.session)
                self.assertNotIn("rol", self.client.session)


    # Prueba de acceso al panel de administración sin permisos, en este caso se intenta acceder al panel sin haber iniciado sesión y se redirige al login
    def test_acceso_panel_admin_sin_permisos(self):
        response = self.client.get(reverse("panel_admin"), follow=True)
        self.assertRedirects(response, "/login/")


# Cada usuario sólo puede tocar lo suyo, aunque cambie el número en la dirección.
class TestPermisos(TestCase):
    def setUp(self):
        # Sin esto, cada reserva guardaría un QR en la carpeta media
        parche = patch.object(Reserva, "generar_qr")
        parche.start()
        self.addCleanup(parche.stop)

        self.roles = {r: Rol.objects.create(rol=r) for r in ("Administrador", "Barbero", "Cliente")}
        self.cliente = self.crear_usuario("cliente", "Cliente")
        self.otro_cliente = self.crear_usuario("otro_cliente", "Cliente")
        self.barbero = self.crear_usuario("barbero", "Barbero")
        self.otro_barbero = self.crear_usuario("otro_barbero", "Barbero")
        self.admin = self.crear_usuario("jefe", "Administrador")

        servicio = Servicio.objects.create(servicio="Corte", descripcion="Corte", precio=1000)
        fecha = date(2030, 1, 5)
        Disponibilidad.objects.create(barbero=self.barbero, fecha=fecha, hora_inicio=time(9), hora_fin=time(10))
        self.reserva = Reserva.objects.create(
            fecha=fecha, hora_inicio=time(9), hora_fin=time(10),
            cliente=self.cliente, barbero=self.barbero, servicio=servicio,
        )
        self.disponibilidad = Disponibilidad.objects.create(
            barbero=self.barbero, fecha=date(2030, 1, 6), hora_inicio=time(9), hora_fin=time(10)
        )

    def crear_usuario(self, nombre, rol):
        return Usuario.objects.create(
            usuario=nombre, correo=f"{nombre}@example.com", telefono=123456789,
            password="1234", rol=self.roles[rol],
        )

    def entrar(self, usuario):
        self.client.post(reverse("login"), {"usuario": usuario.usuario, "password": "1234"})

    def existe_reserva(self):
        return Reserva.objects.filter(id=self.reserva.id).exists()

    def existe_disponibilidad(self):
        return Disponibilidad.objects.filter(id=self.disponibilidad.id).exists()

    def test_cliente_no_elimina_reserva_ajena(self):
        self.entrar(self.otro_cliente)
        response = self.client.get(reverse("eliminarReservaCliente", args=[self.reserva.id]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(self.existe_reserva())

    def test_cliente_elimina_su_reserva(self):
        self.entrar(self.cliente)
        self.client.get(reverse("eliminarReservaCliente", args=[self.reserva.id]))
        self.assertFalse(self.existe_reserva())

    def test_barbero_no_elimina_reserva_ajena(self):
        self.entrar(self.otro_barbero)
        response = self.client.get(reverse("eliminarReservaBarbero", args=[self.reserva.id]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(self.existe_reserva())

    def test_barbero_elimina_su_reserva(self):
        self.entrar(self.barbero)
        self.client.get(reverse("eliminarReservaBarbero", args=[self.reserva.id]))
        self.assertFalse(self.existe_reserva())

    def test_barbero_solo_edita_sus_reservas(self):
        url = reverse("editarReservaBarbero", args=[self.reserva.id])
        self.entrar(self.otro_barbero)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.entrar(self.barbero)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_disponibilidad_ajena_no_se_edita_ni_elimina(self):
        for usuario, codigo in ((self.otro_barbero, 404), (self.cliente, 302)):
            self.entrar(usuario)
            for vista in ("editarDisponibilidad", "eliminarDisponibilidad"):
                with self.subTest(usuario=usuario.usuario, vista=vista):
                    response = self.client.get(reverse(vista, args=[self.disponibilidad.id]))
                    self.assertEqual(response.status_code, codigo)
                    self.assertTrue(self.existe_disponibilidad())

    def test_barbero_y_administrador_gestionan_disponibilidad(self):
        for usuario in (self.barbero, self.admin):
            self.entrar(usuario)
            response = self.client.get(reverse("editarDisponibilidad", args=[self.disponibilidad.id]))
            self.assertEqual(response.status_code, 200)
        self.client.get(reverse("eliminarDisponibilidad", args=[self.disponibilidad.id]))
        self.assertFalse(self.existe_disponibilidad())

    def test_cliente_no_puede_hacerse_administrador(self):
        self.entrar(self.cliente)
        self.client.post(reverse("editarUsuario", args=[self.cliente.id]), {
            "usuario": "cliente", "correo": "cliente@example.com", "telefono": 123456789,
            "password": "1234", "rol": self.roles["Administrador"].id,
        })
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.rol.rol, "Cliente")

    def test_administrador_edita_usuarios(self):
        self.entrar(self.admin)
        response = self.client.get(reverse("editarUsuario", args=[self.cliente.id]))
        self.assertEqual(response.status_code, 200)
