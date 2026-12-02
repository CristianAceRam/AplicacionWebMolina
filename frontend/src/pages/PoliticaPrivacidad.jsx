import EnlaceInstagramRM from '../components/layout/EnlaceInstagramRM'
import LegalLayout from '../components/layout/LegalLayout'

// Políticas de privacidad de los proveedores (comprobadas el 02/12/2026).
const POLITICAS = {
  vercel: 'https://vercel.com/legal/privacy-notice',
  neon: 'https://neon.com/privacy-policy',
  telegram: 'https://telegram.org/privacy',
  instagram: 'https://privacycenter.instagram.com/policy',
  whatsapp: 'https://www.whatsapp.com/legal/privacy-policy-eea',
}

function EnlaceExterno({ href, children }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  )
}

// Lo que falta por concretar (mecanismos de transferencia, NIF, etc.) está en comentarios
// "PENDIENTE": no se ve en la web, pero no se pierde. Lo completa el titular o un profesional.
export default function PoliticaPrivacidad() {
  return (
    <LegalLayout titulo="Política de Privacidad">
      <p>
        En cumplimiento del Reglamento (UE) 2016/679 (RGPD) y la Ley Orgánica 3/2018 (LOPDGDD),
        te informamos del tratamiento de tus datos personales.
      </p>

      <h2>Responsable del tratamiento</h2>
      <ul>
        <li><strong>Denominación social / nombre comercial:</strong> RM — Peluquería · Barbería</li>
        <li><strong>Razón social / titular:</strong> RMolinaStyle</li>
        <li><strong>Contacto:</strong> por Instagram, en <EnlaceInstagramRM /></li>
        {/* PENDIENTE (titular): email de contacto cuando lo haya. */}
      </ul>

      <h2>Datos que tratamos</h2>
      <ul>
        <li>Nombre completo</li>
        <li>Dirección de correo electrónico</li>
        <li>Número de teléfono</li>
        <li>
          Usuario de Instagram — <strong>obligatorio para reservar</strong>. Se guarda en tu perfil
          y puedes cambiarlo en «Mi cuenta».
        </li>
        <li>Historial de citas (servicios, fechas, horas y ciudad de cada cita: Alcalá la Real o Granada)</li>
        <li>Fecha y versión de aceptación de esta política</li>
      </ul>

      <h2>Finalidad del tratamiento</h2>
      <ul>
        <li>Gestionar el registro de usuarios y el acceso al servicio de reservas.</li>
        <li>Gestionar, confirmar y recordar las citas reservadas.</li>
        <li>
          Recordarte tu cita el día anterior: el peluquero puede enviarte un recordatorio por
          WhatsApp, a tu número de teléfono, desde su propio móvil.
        </li>
        <li>Contactar al cliente en caso de cambios o incidencias en su cita.</li>
        <li>
          Usuario de Instagram: canal de contacto del peluquero con el cliente sobre sus citas (en
          Granada, para concretar el lugar de la cita, ya que no hay local fijo). Se pide como
          obligatorio porque es el canal habitual del peluquero para gestionar las citas con sus
          clientes.
          {/* PENDIENTE (titular): justificación de pedirlo obligatorio teniendo ya el teléfono
              (principio de minimización). */}
        </li>
      </ul>

      <h2>Base legal</h2>
      <ul>
        <li>
          <strong>Ejecución de un contrato:</strong> el tratamiento es necesario para la prestación
          del servicio de reservas (art. 6.1.b RGPD).
        </li>
        <li>
          <strong>Consentimiento:</strong> otorgado en el momento del registro mediante aceptación
          expresa de esta política (art. 6.1.a RGPD).
        </li>
      </ul>

      <h2>Destinatarios y encargados del tratamiento</h2>
      <p>Tus datos pueden ser accedidos o procesados por los siguientes encargados:</p>
      <ul>
        <li>
          <strong>Vercel Inc.</strong> — proveedor de alojamiento de la web y de ejecución del
          servidor de la aplicación (funciones ejecutadas en Frankfurt, Unión Europea). Al ser una
          empresa con sede en EE. UU., puede implicar una <strong>transferencia internacional de
          datos</strong>. Las garantías que aplica se describen en su{' '}
          <EnlaceExterno href={POLITICAS.vercel}>política de privacidad</EnlaceExterno>.
          {/* PENDIENTE (titular/profesional): mecanismo de transferencia de Vercel (p. ej. Marco
              de Privacidad de Datos UE-EE. UU. o cláusulas contractuales tipo). */}
        </li>
        <li>
          <strong>Neon</strong> — proveedor de la base de datos (servidores en Frankfurt, Unión
          Europea). Más información en su{' '}
          <EnlaceExterno href={POLITICAS.neon}>política de privacidad</EnlaceExterno>.
          {/* PENDIENTE (titular/profesional): razón social del proveedor (su política redirige
              a la de Databricks) y mecanismo de transferencia, si aplica. */}
        </li>
        <li>
          <strong>Cloudflare, Inc.</strong> — proveedor de red de distribución de contenido (CDN)
          y protección frente a ataques.
        </li>
        <li>
          <strong>Telegram Messenger Inc.</strong> — usado únicamente para notificaciones internas
          al peluquero (recordatorios de citas). Implica una <strong>transferencia internacional
          de datos fuera de la UE</strong>. Más información en su{' '}
          <EnlaceExterno href={POLITICAS.telegram}>política de privacidad</EnlaceExterno>.
          {/* PENDIENTE (titular/profesional): mecanismo de transferencia de Telegram (p. ej.
              cláusulas contractuales tipo o decisión de adecuación). */}
        </li>
      </ul>
      <p>No se ceden datos a terceros con fines comerciales ni publicitarios.</p>

      <h2>Transferencias internacionales</h2>
      <p>
        El uso de Telegram para el envío de notificaciones al peluquero implica la transferencia de
        datos (nombre del cliente, teléfono, usuario de Instagram, fecha, hora y ciudad de la cita)
        a servidores fuera del Espacio Económico Europeo. Las garantías que aplica Telegram se
        describen en su <EnlaceExterno href={POLITICAS.telegram}>política de privacidad</EnlaceExterno>.
        {/* PENDIENTE (titular/profesional): base legal (mecanismo) de esta transferencia. */}
      </p>
      <p>
        El alojamiento de la aplicación lo presta Vercel Inc., empresa con sede en EE. UU. Aunque
        el servidor de la aplicación se ejecuta en Frankfurt (UE), el proveedor puede acceder a
        los datos desde fuera del Espacio Económico Europeo. Las garantías que aplica se describen
        en su <EnlaceExterno href={POLITICAS.vercel}>política de privacidad</EnlaceExterno>.
        {/* PENDIENTE (titular/profesional): base legal de esta transferencia (p. ej. Marco de
            Privacidad de Datos UE-EE. UU. o cláusulas contractuales tipo). */}
      </p>
      <p>
        Cuando el peluquero contacta contigo por Instagram o te envía por WhatsApp el recordatorio
        de tu cita, la comunicación la presta Meta (Instagram y WhatsApp), que puede tratar los
        datos fuera del Espacio Económico Europeo. Más información en las políticas de privacidad
        de <EnlaceExterno href={POLITICAS.instagram}>Instagram</EnlaceExterno> y{' '}
        <EnlaceExterno href={POLITICAS.whatsapp}>WhatsApp</EnlaceExterno>.
        {/* PENDIENTE (titular/profesional): mecanismo de transferencia aplicable y papel de Meta
            en este tratamiento. */}
      </p>

      <h2>Plazo de conservación</h2>
      <p>
        Los datos de tu cuenta se conservan mientras la mantengas activa. El historial de citas se
        borra automáticamente a los 24 meses. Si eliminas tu cuenta, tus datos personales (nombre,
        email, teléfono e Instagram) se anonimizan en ese momento y tus citas futuras se cancelan.
        {/* Los 24 meses son RETENCION_MESES del backend (purga diaria /cron/purga): si se cambia
            allí, cambiarlo aquí. PENDIENTE (titular/profesional): revisar si alguna obligación
            legal exige conservar algún dato más tiempo. */}
      </p>

      <h2>Derechos del interesado</h2>
      <p>
        Puedes ejercer en cualquier momento los siguientes derechos:
      </p>
      <ul>
        <li><strong>Acceso:</strong> conocer qué datos tuyos tratamos.</li>
        <li><strong>Rectificación:</strong> corregir datos inexactos o incompletos.</li>
        <li><strong>Supresión:</strong> solicitar el borrado de tus datos («derecho al olvido»).</li>
        <li><strong>Limitación:</strong> solicitar que suspendamos temporalmente el tratamiento.</li>
        <li><strong>Oposición:</strong> oponerte al tratamiento en determinadas circunstancias.</li>
        <li><strong>Portabilidad:</strong> recibir tus datos en formato estructurado.</li>
      </ul>
      <p>
        Puedes ejercer estos derechos desde tu cuenta (sección «Mi cuenta») o escribiéndonos por
        Instagram a <EnlaceInstagramRM />.
      </p>
      <p>
        Si no obtienes una respuesta satisfactoria, puedes reclamar ante la{' '}
        <strong>Agencia Española de Protección de Datos (AEPD)</strong>{' '}
        en <a href="https://www.aepd.es" target="_blank" rel="noopener noreferrer">www.aepd.es</a>.
      </p>

      <h2>Seguridad</h2>
      <p>
        Aplicamos medidas técnicas y organizativas adecuadas para proteger tus datos: cifrado de
        contraseñas con bcrypt, comunicaciones cifradas mediante HTTPS/TLS, acceso restringido
        a la base de datos y copias de seguridad periódicas.
      </p>

      <h2>Cambios en esta política</h2>
      <p>
        Podemos actualizar esta política para adaptarla a cambios normativos o del servicio.
        Cuando lo hagamos, lo comunicaremos por los canales habituales y, si los cambios son
        sustanciales, solicitaremos de nuevo tu consentimiento.
      </p>
    </LegalLayout>
  )
}
