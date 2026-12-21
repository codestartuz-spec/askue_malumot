import { Globe2 } from 'lucide-react'
import { PdfDynPage } from './Republic'

// Respublika dinamikasi: barcha viloyatlar (R-Dynamic PDF) — reyting, Qashqadaryo qatori ajratilgan, jadval rasmlari.
export const NATION_PROPS = { base: '/nation', perm: 'nation', tab: 'nation', fileLabel: 'Respublika_dinamikasi', scope: 'Respublika', title: 'R-Dinamika',
  rank: true, images: true, uploadKind: 'nation', uploadSub: "Respublika markazi tayyorlagan R-Dynamic PDF'ini (barcha viloyatlar, oy boshidan oxirgi sanagacha) yuklang.",
  Icon: Globe2, origHint: 'Respublika markazi yuborgan asl R-Dynamic PDF fayl', note: "respublika PDF'i bo'yicha", p5: true, unit: 'viloyat' }

export default function Nation() {
  return <PdfDynPage {...NATION_PROPS} />
}
