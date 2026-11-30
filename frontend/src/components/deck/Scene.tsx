// One plant picture. A slide says which parts are drawn, which are hidden behind a "?",
// which pulse, and what moves. Everything is SVG, so a slide costs a few hundred bytes.
import type { ReactNode } from 'react'
import type { Picture } from '../../lib/types'

const INK = '#1E2A3A'
const LEAF = 'M168 118 C196 70 262 66 286 92 C262 134 206 146 168 118 Z'

/** Where a "?" or a pulsing ring sits for each named mark. */
const AT: Record<string, [number, number]> = {
  sky: [46, 44], ground: [160, 244], leaf: [232, 104], stem: [150, 160], air_in: [52, 112], air_out: [282, 46],
  pores: [250, 112], sun: [46, 44], water: [96, 222], co2: [52, 112], o2: [282, 46], bubbles: [276, 62],
  glucose: [226, 160], energy: [92, 160], potato: [222, 232], xylem: [141, 160], phloem: [160, 170],
}

const FLOWS: Record<string, { d: string; colour: string }> = {
  light: { d: 'M72 58 L196 94', colour: '#F5A300' },
  water_in: { d: 'M82 246 Q120 236 146 214', colour: '#2F86D6' },
  water_up: { d: 'M144 212 L144 128 Q150 108 182 112', colour: '#2F86D6' },
  co2_in: { d: 'M70 118 Q130 128 184 108', colour: '#5B6472' },
  co2_out: { d: 'M184 108 Q130 128 70 118', colour: '#5B6472' },
  o2_in: { d: 'M280 60 L242 92', colour: '#1D7A55' },
  o2_out: { d: 'M242 90 L282 56', colour: '#1D7A55' },
  food_down: { d: 'M190 114 Q158 118 158 150 L158 210 Q168 232 196 232', colour: '#B4540A' },
  breath: { d: 'M66 150 Q110 120 180 108', colour: '#5B6472' },
}

const Label = ({ x, y, children }: { x: number; y: number; children: string }) => (
  <text x={x} y={y} textAnchor="middle" fontSize="11" fontWeight="700" fill={INK}>{children}</text>
)

const Bubble = ({ x, y, r, fill, text }: { x: number; y: number; r: number; fill: string; text?: string }) => (
  <g className="sc-float">
    <circle cx={x} cy={y} r={r} fill={fill} stroke={INK} strokeWidth="2.5" />
    {text && <Label x={x} y={y + 4}>{text}</Label>}
  </g>
)

const PARTS: Record<string, ReactNode> = {
  soil: <path d="M0 200 Q80 188 160 200 T320 200 L320 260 L0 260 Z" fill="#B98A5A" stroke={INK} strokeWidth="2.5" />,
  root: <path d="M150 200 L150 244 M150 212 L118 238 M150 218 L184 242 M150 230 L132 252" stroke="#6B4423" strokeWidth="5" fill="none" strokeLinecap="round" />,
  stem: <path d="M150 202 L150 100 M150 122 L178 118 M150 162 L118 150" stroke="#2E8B57" strokeWidth="14" fill="none" strokeLinecap="round" />,
  leaf: (
    <g>
      <path d={LEAF} fill="#2BB673" stroke={INK} strokeWidth="3" />
      <path d="M172 116 L270 92" stroke={INK} strokeWidth="2" fill="none" />
      <path d="M120 150 C96 118 60 126 52 150 C74 172 104 170 120 150 Z" fill="#2BB673" stroke={INK} strokeWidth="3" />
      <path d="M150 100 C128 82 134 56 154 46 C176 62 174 88 150 100 Z" fill="#2BB673" stroke={INK} strokeWidth="3" />
    </g>
  ),
  sun: (
    <g className="sc-sun">
      <path d="M46 8v12M46 68v12M10 44h12M70 44h12M21 19l8 8M63 61l8 8M71 19l-8 8M29 61l-8 8" stroke="#F5A300" strokeWidth="4" strokeLinecap="round" />
      <circle cx="46" cy="44" r="19" fill="#FFC93C" stroke={INK} strokeWidth="3" />
    </g>
  ),
  water: (
    <g>
      {[[70, 220], [94, 236], [114, 214]].map(([x, y]) => (
        <path key={x} className="sc-float" d={`M${x} ${y - 14} q11 15 0 21 q-11 -6 0 -21 Z`} fill="#3DA5F4" stroke={INK} strokeWidth="2.5" />
      ))}
      <Label x={76} y={254}>WATER</Label>
    </g>
  ),
  co2: <g><Bubble x={52} y={112} r={19} fill="#D9DEE6" text="CO₂" /><Bubble x={30} y={142} r={11} fill="#D9DEE6" /></g>,
  o2: <g><Bubble x={284} y={46} r={18} fill="#C9F0FF" text="O₂" /><Bubble x={252} y={30} r={10} fill="#C9F0FF" /></g>,
  bubbles: <g><Bubble x={270} y={66} r={9} fill="#C9F0FF" /><Bubble x={290} y={44} r={13} fill="#C9F0FF" /><Bubble x={262} y={34} r={6} fill="#C9F0FF" /></g>,
  glucose: (
    <g className="sc-float">
      <path d="M212 154 l14 -8 14 8 0 16 -14 8 -14 -8 Z" fill="#FFFFFF" stroke={INK} strokeWidth="2.5" />
      <Label x={226} y={192}>FOOD</Label>
    </g>
  ),
  potato: <g><ellipse cx="222" cy="232" rx="30" ry="18" fill="#D9A55B" stroke={INK} strokeWidth="3" /><path d="M150 222 Q180 226 194 232" stroke="#6B4423" strokeWidth="4" fill="none" /><path d="M214 228h.1M232 236h.1M228 224h.1" stroke={INK} strokeWidth="3" strokeLinecap="round" /></g>,
  xylem: <g><path d="M145 202 L145 104" stroke="#3DA5F4" strokeWidth="4" fill="none" /><Label x={112} y={186}>XYLEM</Label></g>,
  phloem: <g><path d="M156 104 L156 202" stroke="#F28C28" strokeWidth="4" fill="none" /><Label x={194} y={182}>PHLOEM</Label></g>,
  red_ink: <g><path d="M118 214 h64 l-6 40 h-52 Z" fill="#E4574C" fillOpacity="0.75" stroke={INK} strokeWidth="3" /><path d="M150 200 L150 110" stroke="#E4574C" strokeWidth="4" fill="none" /></g>,
  energy: <path className="sc-float" d="M96 134 L78 166 h14 l-8 26 28 -36 h-15 l10 -22 Z" fill="#FFC93C" stroke={INK} strokeWidth="2.5" strokeLinejoin="round" />,
  person: <g><circle cx="48" cy="132" r="16" fill="#F2C29B" stroke={INK} strokeWidth="3" /><path d="M28 192 q20 -52 40 0 Z" fill="#7B61FF" stroke={INK} strokeWidth="3" /><path d="M56 138 q4 3 8 0" stroke={INK} strokeWidth="2" fill="none" /></g>,
}

/** A magnified circle of the leaf. */
function Zoom({ kind }: { kind: NonNullable<Picture['zoom']> }) {
  return (
    <g className="sc-pop">
      <path d="M232 104 L214 178" stroke={INK} strokeWidth="2" strokeDasharray="4 4" />
      <circle cx="248" cy="196" r="52" fill="#D8F3DC" stroke={INK} strokeWidth="4" />
      {kind === 'blank' && <text x="248" y="212" textAnchor="middle" fontSize="44" fontWeight="800" fill={INK}>?</text>}
      {kind === 'chlorophyll' && (
        <g>
          {[[226, 176], [262, 172], [240, 202], [276, 204], [220, 214]].map(([x, y]) => (
            <ellipse key={`${x}-${y}`} cx={x} cy={y} rx="12" ry="8" fill="#1D7A55" stroke={INK} strokeWidth="2" />
          ))}
          <Label x={248} y={236}>GREEN COLOUR</Label>
        </g>
      )}
      {kind === 'stomata' && (
        <g>
          {[[232, 180], [268, 206]].map(([x, y]) => (
            <g key={x}>
              <path d={`M${x} ${y - 16} q-18 16 0 32 q-7 -16 0 -32 M${x} ${y - 16} q18 16 0 32 q7 -16 0 -32`} fill="#2BB673" stroke={INK} strokeWidth="2.5" />
            </g>
          ))}
          <Label x={248} y={240}>STOMATA</Label>
        </g>
      )}
    </g>
  )
}

export default function Scene({ picture }: { picture: Picture }) {
  const { parts, mystery = [], focus = [], flows = [], night, zoom } = picture
  const label = `Plant picture: ${parts.join(', ')}${mystery.length ? ', with a question mark' : ''}`
  return (
    <svg className={`sc${night ? ' night' : ''}`} viewBox="0 0 320 260" role="img" aria-label={label}>
      <rect width="320" height="260" fill={night ? '#2C3A5C' : '#DDF1FF'} />
      {night && <path d="M284 24 a20 20 0 1 0 14 32 a16 16 0 0 1 -14 -32" fill="#FFF3B0" stroke={INK} strokeWidth="2.5" />}
      {Object.keys(PARTS).filter((name) => parts.includes(name)).map((name) => <g key={name}>{PARTS[name]}</g>)}
      {flows.map((name) => FLOWS[name] && (
        <g key={name}>
          <path d={FLOWS[name].d} className="sc-flow" stroke={FLOWS[name].colour} />
          <circle r="5" fill={FLOWS[name].colour} stroke="#FFFFFF" strokeWidth="1.5">
            <animateMotion dur="1.6s" repeatCount="indefinite" path={FLOWS[name].d} />
          </circle>
        </g>
      ))}
      {zoom && <Zoom kind={zoom} />}
      {focus.map((name) => AT[name] && <circle key={name} className="sc-ring" cx={AT[name][0]} cy={AT[name][1]} r="30" />)}
      {mystery.map((name) => AT[name] && (
        <g key={name} className="sc-pop">
          <circle cx={AT[name][0]} cy={AT[name][1]} r="15" fill="#FF6B5B" stroke={INK} strokeWidth="3" />
          <text x={AT[name][0]} y={AT[name][1] + 6} textAnchor="middle" fontSize="18" fontWeight="800" fill={INK}>?</text>
        </g>
      ))}
    </svg>
  )
}
