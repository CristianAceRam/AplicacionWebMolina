import { INSTAGRAM_RM } from '../../constants/contacto'
import { urlInstagram } from '../../utils/instagram'

// Enlace "@rmolinastyle" al Instagram del negocio (canal de contacto de las páginas legales).
export default function EnlaceInstagramRM() {
  return (
    <a href={urlInstagram(INSTAGRAM_RM)} target="_blank" rel="noopener noreferrer">
      @{INSTAGRAM_RM}
    </a>
  )
}
