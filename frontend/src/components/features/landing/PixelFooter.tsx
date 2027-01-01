import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView, useReducedMotion } from 'motion/react'

const BLUE = '#0099FF'
const SKY = '#57C1FF'
const MIST = '#BCE6FF'
const HAZE = '#F2FAFF'
const WHITE = '#FFFFFF'
const U = 4 // one art pixel = 4 screen pixels, at every width

function R({ x, y, w, h, c }: { x: number; y: number; w: number; h: number; c: string }) {
  return <rect x={x * U} y={y * U} width={w * U} height={h * U} fill={c} />
}

function Dither({ id, color }: { id: string; color: string }) {
  return (
    <pattern id={id} width={2 * U} height={2 * U} patternUnits="userSpaceOnUse">
      <rect width={U} height={U} fill={color} />
      <rect x={U} y={U} width={U} height={U} fill={color} />
    </pattern>
  )
}

/** Full-width scene. Children are drawn around the horizontal center at a fixed 4px grid. */
function Scene({
  height,
  back,
  children,
}: {
  height: number
  back: (id: string) => ReactNode
  children: ReactNode
}) {
  const id = useId().replace(/:/g, '')
  return (
    <svg
      aria-hidden="true"
      className="block w-full"
      height={height}
      shapeRendering="crispEdges"
      width="100%"
    >
      <defs>
        <Dither color={MIST} id={`${id}m`} />
        <Dither color={SKY} id={`${id}s`} />
        <Dither color={WHITE} id={`${id}w`} />
        <Dither color={HAZE} id={`${id}h`} />
        <Dither color={BLUE} id={`${id}b`} />
        {/* Repeating irregular dripping edge into white for 100% width coverage */}
        <pattern
          height={8 * U}
          id={`${id}drip`}
          patternUnits="userSpaceOnUse"
          width={32 * U}
        >
          <rect fill={WHITE} height={2 * U} width={32 * U} y={6 * U} />
          <rect fill={WHITE} height={3 * U} width={4 * U} x={0} y={4 * U} />
          <rect fill={WHITE} height={5 * U} width={2 * U} x={6 * U} y={2 * U} />
          <rect fill={WHITE} height={2 * U} width={5 * U} x={10 * U} y={5 * U} />
          <rect fill={WHITE} height={4 * U} width={3 * U} x={17 * U} y={3 * U} />
          <rect fill={WHITE} height={6 * U} width={2 * U} x={22 * U} y={1 * U} />
          <rect fill={WHITE} height={3 * U} width={5 * U} x={26 * U} y={4 * U} />
          <rect fill={WHITE} height={U} width={U} x={3 * U} y={2 * U} />
          <rect fill={WHITE} height={U} width={U} x={8 * U} y={3 * U} />
          <rect fill={WHITE} height={U} width={U} x={14 * U} y={3 * U} />
          <rect fill={WHITE} height={U} width={U} x={19 * U} y={1 * U} />
          <rect fill={WHITE} height={U} width={U} x={25 * U} y={2 * U} />
          <rect fill={WHITE} height={U} width={U} x={30 * U} y={3 * U} />
        </pattern>
      </defs>
      {back(id)}
      <svg overflow="visible" x="50%">
        {children}
      </svg>
    </svg>
  )
}

function Cloud({ x, y, w = 24 }: { x: number; y: number; w?: number }) {
  return (
    <g>
      <R c={WHITE} h={2} w={w - 8} x={x + 4} y={y} />
      <R c={WHITE} h={2} w={w - 2} x={x + 1} y={y + 2} />
      <R c={HAZE} h={2} w={w} x={x} y={y + 4} />
      {Array.from({ length: Math.floor(w / 2) }, (_, i) => (
        <R c={HAZE} h={1} key={i} w={1} x={x + i * 2} y={y + 6} />
      ))}
    </g>
  )
}

function FlyingBird({
  x,
  y,
  wingsUp,
  wobbleDelay,
  active,
}: {
  x: number
  y: number
  wingsUp: boolean
  wobbleDelay: number
  active: boolean
}) {
  return (
    <motion.g
      animate={active ? { y: [0, -U, 0, U, 0] } : { y: 0 }}
      transition={{
        duration: 2.2,
        delay: wobbleDelay,
        repeat: active ? Infinity : 0,
        ease: (t: number) => Math.round(t * 4) / 4,
      }}
    >
      {/* Frame 1: wings up (faces right) */}
      <g style={{ opacity: wingsUp ? 1 : 0 }}>
        <R c={BLUE} h={1} w={2} x={x} y={y} />
        <R c={BLUE} h={1} w={2} x={x + 2} y={y + 1} />
        <R c={WHITE} h={1} w={1} x={x + 3} y={y + 1} />
        <R c={BLUE} h={1} w={2} x={x + 4} y={y} />
      </g>
      {/* Frame 2: wings down (faces right) */}
      <g style={{ opacity: wingsUp ? 0 : 1 }}>
        <R c={BLUE} h={1} w={2} x={x} y={y + 2} />
        <R c={BLUE} h={1} w={2} x={x + 2} y={y + 1} />
        <R c={WHITE} h={1} w={1} x={x + 3} y={y + 1} />
        <R c={BLUE} h={1} w={2} x={x + 4} y={y + 2} />
      </g>
    </motion.g>
  )
}

function Stall({ x, roof }: { x: number; roof: string }) {
  return (
    <g>
      <R c={roof} h={2} w={14} x={x + 3} y={27} />
      <R c={roof} h={2} w={18} x={x + 1} y={29} />
      <R c={roof} h={2} w={20} x={x} y={31} />
      {[0, 4, 8, 12, 16].map((i) => (
        <R c={roof} h={1} key={i} w={2} x={x + i + 1} y={33} />
      ))}
      {[2, 6, 10, 14].map((i) => (
        <R c={WHITE} h={1} key={i} w={2} x={x + i + 1} y={33} />
      ))}
      <R c={BLUE} h={8} w={1} x={x + 2} y={34} />
      <R c={BLUE} h={8} w={1} x={x + 17} y={34} />
      <R c={WHITE} h={4} w={14} x={x + 3} y={34} />
      <R c={SKY} h={2} w={3} x={x + 5} y={36} />
      <R c={BLUE} h={3} w={3} x={x + 11} y={35} />
      <R c={SKY} h={4} w={14} x={x + 3} y={38} />
      <R c={HAZE} h={1} w={14} x={x + 3} y={38} />
    </g>
  )
}

function ClockTower({ x }: { x: number }) {
  return (
    <g>
      <R c={BLUE} h={4} w={1} x={x + 8} y={8} />
      <R c={WHITE} h={2} w={4} x={x + 9} y={8} />
      <R c={BLUE} h={2} w={7} x={x + 5} y={12} />
      <R c={BLUE} h={2} w={13} x={x + 2} y={14} />
      <R c={BLUE} h={2} w={17} x={x} y={16} />
      <R c={WHITE} h={11} w={13} x={x + 2} y={18} />
      <R c={BLUE} h={11} w={1} x={x + 2} y={18} />
      <R c={BLUE} h={11} w={1} x={x + 14} y={18} />
      <R c={HAZE} h={7} w={7} x={x + 5} y={20} />
      <R c={BLUE} h={1} w={7} x={x + 5} y={20} />
      <R c={BLUE} h={1} w={7} x={x + 5} y={26} />
      <R c={BLUE} h={5} w={1} x={x + 5} y={21} />
      <R c={BLUE} h={5} w={1} x={x + 11} y={21} />
      <R c={BLUE} h={3} w={1} x={x + 8} y={21} />
      <R c={BLUE} h={1} w={2} x={x + 8} y={23} />
      <R c={BLUE} h={2} w={15} x={x + 1} y={29} />
      <R c={SKY} h={11} w={13} x={x + 2} y={31} />
      <R c={BLUE} h={11} w={1} x={x + 2} y={31} />
      <R c={BLUE} h={11} w={1} x={x + 14} y={31} />
      <R c={WHITE} h={4} w={3} x={x + 7} y={33} />
      <R c={BLUE} h={4} w={5} x={x + 6} y={38} />
      <R c={HAZE} h={3} w={3} x={x + 7} y={39} />
    </g>
  )
}

function CrateStack({ x }: { x: number }) {
  return (
    <g>
      <R c={SKY} h={4} w={5} x={x} y={38} />
      <R c={BLUE} h={1} w={5} x={x} y={38} />
      <R c={HAZE} h={4} w={5} x={x + 6} y={38} />
      <R c={BLUE} h={1} w={5} x={x + 6} y={38} />
      <R c={WHITE} h={4} w={5} x={x + 3} y={34} />
      <R c={BLUE} h={1} w={5} x={x + 3} y={34} />
    </g>
  )
}

function Buoys({ active }: { active: boolean }) {
  return (
    <motion.g
      animate={active ? { y: [0, U, 0] } : { y: 0 }}
      transition={{
        duration: 2.8,
        repeat: active ? Infinity : 0,
        ease: (t: number) => Math.round(t * 2) / 2,
      }}
    >
      {[-34, 26].map((x) => (
        <g key={x}>
          <R c={WHITE} h={1} w={2} x={x + 1} y={44} />
          <R c={BLUE} h={2} w={2} x={x + 1} y={45} />
          <R c={WHITE} h={1} w={4} x={x} y={47} />
          <R c={BLUE} h={2} w={4} x={x} y={48} />
        </g>
      ))}
    </motion.g>
  )
}

function WaterReflection({ x, y, w }: { x: number; y: number; w: number }) {
  return (
    <g>
      <R c={WHITE} h={1} w={w} x={x} y={y} />
      <R c={HAZE} h={1} w={Math.max(4, w - 4)} x={x + 2} y={y + 2} />
      <R c={WHITE} h={1} w={Math.max(3, w - 8)} x={x + 4} y={y + 4} />
    </g>
  )
}

/** TOP SCENE: PASAR HARBOR (280px = 70 * U high) with sailing Pinisi on foreground water lane */
function Harbor({ sceneWidth, active }: { sceneWidth: number; active: boolean }) {
  // Full off-screen left to full off-screen right distance in screen px
  const travel = Math.ceil(sceneWidth / 2) + 180
  const skySpan = Math.ceil(sceneWidth / 2) + 120
  const [wingsUp, setWingsUp] = useState(true)

  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(() => {
      setWingsUp((prev) => !prev)
    }, 250)
    return () => window.clearInterval(timer)
  }, [active])

  const frameUp = active ? wingsUp : true

  return (
    <Scene
      back={(id) => (
        <>
          {/* Sky fill (#BCE6FF) with soft upper haze dither */}
          <rect fill={MIST} height={42 * U} width="100%" y={0} />
          <rect fill={HAZE} height={4 * U} width="100%" y={0} />
          <rect fill={`url(#${id}h)`} height={4 * U} width="100%" y={4 * U} />

          {/* Sea band 1: checkerboard dither horizon */}
          <rect fill={MIST} height={6 * U} width="100%" y={42 * U} />
          <rect fill={`url(#${id}s)`} height={6 * U} width="100%" y={42 * U} />

          {/* Sea band 2: solid #57C1FF (harbor channel + foreground sailing lane) */}
          <rect fill={SKY} height={10 * U} width="100%" y={48 * U} />

          {/* Sea band 3: deeper dithered water */}
          <rect fill={SKY} height={5 * U} width="100%" y={58 * U} />
          <rect fill={`url(#${id}b)`} height={5 * U} width="100%" y={58 * U} />

          {/* Irregular dripping dithered edge into white middle band */}
          <rect fill={SKY} height={7 * U} width="100%" y={63 * U} />
          <rect fill={`url(#${id}w)`} height={3 * U} width="100%" y={62 * U} />
          <rect fill={`url(#${id}drip)`} height={8 * U} width="100%" y={62 * U} />
        </>
      )}
      height={70 * U}
    >
      {/* Dithered clouds across 360px, 1440px, and 1920px */}
      <Cloud w={26} x={-215} y={7} />
      <Cloud w={22} x={-130} y={4} />
      <Cloud w={28} x={-52} y={8} />
      <Cloud w={24} x={34} y={5} />
      <Cloud w={26} x={118} y={9} />
      <Cloud w={22} x={198} y={6} />

      {/* Two flocks of 3 flying birds (25s left->right, 40s right->left flipped) */}
      <motion.g
        animate={active ? { x: [-skySpan, skySpan] } : { x: -64 }}
        initial={{ x: active ? -skySpan : -64 }}
        transition={
          active ? { duration: 25, repeat: Infinity, ease: 'linear' } : { duration: 0 }
        }
      >
        <FlyingBird active={active} wingsUp={frameUp} wobbleDelay={0} x={-12} y={11} />
        <FlyingBird active={active} wingsUp={!frameUp} wobbleDelay={0.5} x={-2} y={14} />
        <FlyingBird active={active} wingsUp={frameUp} wobbleDelay={1.1} x={8} y={10} />
      </motion.g>

      <motion.g
        animate={active ? { x: [skySpan, -skySpan] } : { x: 84 }}
        initial={{ x: active ? skySpan : 84 }}
        transition={
          active ? { duration: 40, repeat: Infinity, ease: 'linear' } : { duration: 0 }
        }
      >
        <g transform="scale(-1, 1)">
          <FlyingBird active={active} wingsUp={!frameUp} wobbleDelay={0.3} x={-14} y={16} />
          <FlyingBird active={active} wingsUp={frameUp} wobbleDelay={0.9} x={-3} y={19} />
          <FlyingBird active={active} wingsUp={!frameUp} wobbleDelay={1.5} x={7} y={15} />
        </g>
      </motion.g>

      {/* Distant stepped pixel hills spanning wide */}
      {[
        { x: -250, w: 68, h: 9 },
        { x: -195, w: 74, h: 12 },
        { x: -130, w: 64, h: 8 },
        { x: -48, w: 86, h: 10 },
        { x: 46, w: 78, h: 11 },
        { x: 132, w: 72, h: 9 },
        { x: 196, w: 68, h: 12 },
      ].map((hill) => (
        <g key={hill.x}>
          <R c={SKY} h={hill.h - 4} w={hill.w - 16} x={hill.x + 8} y={42 - hill.h} />
          <R c={SKY} h={hill.h - 2} w={hill.w - 8} x={hill.x + 4} y={42 - hill.h + 2} />
          <R c={SKY} h={4} w={hill.w} x={hill.x} y={38} />
          <R c={HAZE} h={1} w={hill.w - 20} x={hill.x + 10} y={42 - hill.h} />
        </g>
      ))}

      {/* Back layer: Long wooden pier, posts, clock tower, stalls, crates & buoys (y <= 50) */}
      <R c={BLUE} h={2} w={500} x={-250} y={42} />
      <R c={SKY} h={1} w={500} x={-250} y={42} />
      {[-240, -216, -192, -168, -144, -120, -96, -72, -48, -24, 0, 24, 48, 72, 96, 120, 144, 168, 192, 216, 240].map(
        (px) => (
          <R c={BLUE} h={6} key={px} w={2} x={px} y={44} />
        ),
      )}

      <Stall roof={BLUE} x={-224} />
      <CrateStack x={-198} />
      <Stall roof={SKY} x={-174} />
      <Stall roof={BLUE} x={-124} />
      <CrateStack x={-96} />
      <Stall roof={SKY} x={-76} />
      <CrateStack x={-50} />

      <ClockTower x={46} />
      <Stall roof={BLUE} x={72} />
      <CrateStack x={98} />
      <Stall roof={SKY} x={118} />
      <Stall roof={BLUE} x={168} />
      <CrateStack x={196} />
      <Stall roof={SKY} x={216} />

      {/* Buoys anchored near the pier (behind the foreground sailing lane) */}
      <Buoys active={active} />

      {/* Pier & building reflections */}
      <WaterReflection w={14} x={-220} y={49} />
      <WaterReflection w={14} x={-170} y={50} />
      <WaterReflection w={14} x={-120} y={49} />
      <WaterReflection w={14} x={-72} y={50} />
      <WaterReflection w={14} x={48} y={49} />
      <WaterReflection w={14} x={75} y={50} />
      <WaterReflection w={14} x={121} y={49} />
      <WaterReflection w={14} x={171} y={50} />

      {/* Foreground water lane (y = 52..56): Sailing Pinisi NEVER collides with pier or buoys */}
      <motion.g
        animate={active ? { x: [-travel, travel] } : { x: 0 }}
        initial={{ x: active ? -travel : 0 }}
        transition={
          active
            ? { duration: 35, repeat: Infinity, ease: 'linear' }
            : { duration: 0 }
        }
      >
        {/* Flickering wake behind the sailing boat (stern is on left since it sails left -> right) */}
        <motion.g
          animate={active ? { opacity: [0.35, 1, 0.45, 0.9] } : { opacity: 0.7 }}
          transition={{
            duration: 1.4,
            repeat: active ? Infinity : 0,
            ease: (t: number) => Math.round(t * 3) / 3,
          }}
        >
          <R c={WHITE} h={1} w={7} x={-31} y={54} />
          <R c={HAZE} h={1} w={9} x={-42} y={55} />
          <R c={WHITE} h={1} w={5} x={-37} y={56} />
          <R c={HAZE} h={1} w={6} x={-50} y={54} />
        </motion.g>

        {/* Moving reflection synced horizontally with the boat */}
        <WaterReflection w={28} x={-14} y={57} />

        {/* Pinisi boat with gentle 1-pixel stepped bob (faces right for left -> right sailing) */}
        <motion.g
          animate={active ? { y: [0, U, 0] } : { y: 0 }}
          transition={{
            duration: 2.6,
            repeat: active ? Infinity : 0,
            ease: (t: number) => Math.round(t * 2) / 2,
          }}
        >
          {/* Twin masts & pennant */}
          <R c={BLUE} h={27} w={1} x={6} y={23} />
          <R c={BLUE} h={22} w={1} x={-10} y={28} />
          <R c={BLUE} h={3} w={5} x={1} y={22} />
          <R c={WHITE} h={1} w={3} x={2} y={23} />

          {/* Main billowing sails */}
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <R
              c={i % 2 ? HAZE : WHITE}
              h={3}
              key={`main-${i}`}
              w={3 + i * 2}
              x={6 - (3 + i * 2)}
              y={27 + i * 3}
            />
          ))}
          {/* Aft sail */}
          {[0, 1, 2, 3, 4].map((i) => (
            <R
              c={i % 2 ? HAZE : WHITE}
              h={3}
              key={`aft-${i}`}
              w={2 + i * 2}
              x={-10 - (2 + i * 2)}
              y={30 + i * 3}
            />
          ))}
          {/* Forward jib sails (pointing right) */}
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <R
              c={i % 2 ? MIST : SKY}
              h={3}
              key={`jib-${i}`}
              w={1 + i * 2}
              x={8}
              y={27 + i * 3}
            />
          ))}
          {/* Forward bowsprit pointing right */}
          <R c={BLUE} h={1} w={9} x={22} y={48} />

          {/* Cargo crates on deck */}
          <R c={SKY} h={4} w={5} x={-5} y={46} />
          <R c={BLUE} h={1} w={5} x={-5} y={46} />
          <R c={HAZE} h={4} w={5} x={1} y={46} />
          <R c={BLUE} h={1} w={5} x={1} y={46} />
          <R c={WHITE} h={3} w={4} x={-2} y={43} />

          {/* Pinisi hull on foreground water lane (y = 50..55) */}
          <R c={BLUE} h={2} w={48} x={-23} y={50} />
          <R c={BLUE} h={2} w={42} x={-20} y={52} />
          <R c={BLUE} h={2} w={34} x={-16} y={54} />
          <R c={WHITE} h={1} w={34} x={-17} y={52} />
        </motion.g>
      </motion.g>
    </Scene>
  )
}

function PixelFish({ x, y, c = BLUE }: { x: number; y: number; c?: string }) {
  return (
    <g>
      <R c={c} h={3} w={2} x={x} y={y + 1} />
      <R c={SKY} h={1} w={1} x={x + 2} y={y + 2} />
      <R c={c} h={3} w={5} x={x + 3} y={y + 1} />
      <R c={c} h={5} w={3} x={x + 4} y={y} />
      <R c={WHITE} h={1} w={1} x={x + 7} y={y + 1} />
    </g>
  )
}

function PixelTurtle({ x, y }: { x: number; y: number }) {
  return (
    <g>
      {/* Shell */}
      <R c={BLUE} h={2} w={8} x={x + 4} y={y} />
      <R c={BLUE} h={3} w={12} x={x + 2} y={y + 2} />
      <R c={SKY} h={2} w={6} x={x + 5} y={y + 1} />
      <R c={HAZE} h={1} w={4} x={x + 6} y={y + 2} />
      {/* Head pointing right */}
      <R c={SKY} h={3} w={4} x={x + 14} y={y + 2} />
      <R c={WHITE} h={1} w={1} x={x + 16} y={y + 2} />
      {/* Flippers & tail */}
      <R c={BLUE} h={2} w={3} x={x} y={y + 3} />
      <R c={SKY} h={3} w={4} x={x + 3} y={y + 5} />
      <R c={BLUE} h={3} w={4} x={x + 10} y={y + 5} />
    </g>
  )
}

function Seaweed({
  x,
  height,
  delay = 0,
  active,
}: {
  x: number
  height: number
  delay?: number
  active: boolean
}) {
  const baseY = 88
  const segments = Math.max(4, Math.floor(height / 3))
  return (
    <motion.g
      animate={active ? { rotate: [-4, 4, -4] } : { rotate: 0 }}
      style={{ transformOrigin: `${(x + 2) * U}px ${baseY * U}px` }}
      transition={{
        duration: 4.2 + delay,
        delay,
        repeat: active ? Infinity : 0,
        ease: (t: number) => Math.round(t * 4) / 4,
      }}
    >
      {Array.from({ length: segments }, (_, i) => {
        const y = baseY - (i + 1) * 3
        const swayOffset = i % 2 === 0 ? 0 : 1
        return (
          <g key={i}>
            <R c={i % 2 === 0 ? BLUE : SKY} h={3} w={2} x={x + swayOffset} y={y} />
            {i > 0 && i % 2 === 1 && <R c={MIST} h={1} w={2} x={x + swayOffset + 2} y={y + 1} />}
            {i > 1 && i % 2 === 0 && <R c={SKY} h={1} w={2} x={x + swayOffset - 2} y={y + 1} />}
          </g>
        )
      })}
    </motion.g>
  )
}

/** BOTTOM SCENE: PEARL REEF (360px = 90 * U high) — unique left/center/right composition */
function Reef({ sceneWidth, active }: { sceneWidth: number; active: boolean }) {
  const swimSpan = Math.ceil(sceneWidth / 2) + 140

  return (
    <Scene
      back={(id) => (
        <>
          {/* Layered dither fading from white into #BCE6FF */}
          <rect fill={WHITE} height={4 * U} width="100%" y={0} />
          <rect fill={HAZE} height={4 * U} width="100%" y={4 * U} />
          <rect fill={`url(#${id}w)`} height={4 * U} width="100%" y={4 * U} />
          <rect fill={MIST} height={4 * U} width="100%" y={8 * U} />
          <rect fill={`url(#${id}h)`} height={4 * U} width="100%" y={8 * U} />

          {/* Main underwater depth bands */}
          <rect fill={MIST} height={38 * U} width="100%" y={12 * U} />
          <rect fill={MIST} height={10 * U} width="100%" y={50 * U} />
          <rect fill={`url(#${id}s)`} height={10 * U} width="100%" y={50 * U} />
          <rect fill={SKY} height={16 * U} width="100%" y={60 * U} />
          <rect fill={SKY} height={8 * U} width="100%" y={76 * U} />
          <rect fill={`url(#${id}b)`} height={8 * U} width="100%" y={76 * U} />
          <rect fill={BLUE} height={6 * U} width="100%" y={84 * U} />
        </>
      )}
      height={90 * U}
    >
      {/* Four wide diagonal light beams made of dithered pixels (softly fading) */}
      <motion.g
        animate={active ? { opacity: [0.5, 0.92, 0.5] } : { opacity: 0.7 }}
        transition={{ duration: 6, repeat: active ? Infinity : 0, ease: 'easeInOut' }}
      >
        {[-155, -65, 25, 115].map((bx, idx) =>
          Array.from({ length: 16 }, (_, i) => (
            <g key={`beam-${bx}-${i}`}>
              <R c={HAZE} h={3} w={idx % 2 === 0 ? 12 : 10} x={bx + i * 3} y={6 + i * 3} />
              {i % 2 === idx % 2 && <R c={WHITE} h={2} w={4} x={bx + i * 3 + 2} y={6 + i * 3} />}
            </g>
          )),
        )}
      </motion.g>

      {/* Depth 1: Far asymmetrical seabed rocks across full width */}
      <R c={SKY} h={14} w={62} x={-245} y={64} />
      <R c={SKY} h={18} w={54} x={-192} y={60} />
      <R c={SKY} h={12} w={74} x={-140} y={66} />
      <R c={SKY} h={10} w={92} x={-48} y={68} />
      <R c={SKY} h={16} w={66} x={56} y={62} />
      <R c={SKY} h={20} w={68} x={128} y={58} />
      <R c={SKY} h={14} w={64} x={196} y={64} />

      {/* Swimming marine life (mid-water) */}
      {/* School 1: swimming left -> right */}
      <motion.g
        animate={active ? { x: [-swimSpan, swimSpan] } : { x: -40 }}
        initial={{ x: active ? -swimSpan : -40 }}
        transition={
          active ? { duration: 22, repeat: Infinity, ease: 'linear' } : { duration: 0 }
        }
      >
        <PixelFish c={BLUE} x={-20} y={24} />
        <PixelFish c={SKY} x={-8} y={30} />
        <PixelFish c={BLUE} x={4} y={22} />
        <PixelFish c={SKY} x={14} y={28} />
      </motion.g>

      {/* School 2: swimming right -> left (flipped to face left) */}
      <motion.g
        animate={active ? { x: [swimSpan, -swimSpan] } : { x: 60 }}
        initial={{ x: active ? swimSpan : 60 }}
        transition={
          active ? { duration: 29, repeat: Infinity, ease: 'linear' } : { duration: 0 }
        }
      >
        <g transform="scale(-1, 1)">
          <PixelFish c={BLUE} x={-14} y={36} />
          <PixelFish c={BLUE} x={0} y={42} />
          <PixelFish c={SKY} x={12} y={38} />
        </g>
      </motion.g>

      {/* One sea turtle crossing slowly */}
      <motion.g
        animate={active ? { x: [-swimSpan, swimSpan] } : { x: -110 }}
        initial={{ x: active ? -swimSpan : -110 }}
        transition={
          active ? { duration: 42, repeat: Infinity, ease: 'linear' } : { duration: 0 }
        }
      >
        <PixelTurtle x={0} y={15} />
      </motion.g>

      {/* Depth 2 — LEFT ONLY: One rising bar chart made of coral */}
      <g>
        {[
          { x: -148, h: 12, c: SKY },
          { x: -136, h: 18, c: SKY },
          { x: -124, h: 25, c: BLUE },
          { x: -112, h: 33, c: BLUE },
          { x: -100, h: 42, c: BLUE },
        ].map((bar) => (
          <g key={bar.x}>
            <R c={bar.c} h={bar.h} w={8} x={bar.x} y={82 - bar.h} />
            <R c={HAZE} h={2} w={8} x={bar.x} y={82 - bar.h} />
            <R c={MIST} h={2} w={4} x={bar.x + 2} y={82 - bar.h + 4} />
            {/* Organic coral side polyps */}
            <R c={bar.c} h={3} w={2} x={bar.x - 2} y={82 - bar.h + 6} />
            <R c={SKY} h={2} w={2} x={bar.x + 8} y={82 - bar.h + 10} />
          </g>
        ))}
        {/* Coral base rock */}
        <R c={BLUE} h={5} w={64} x={-154} y={80} />
      </g>

      {/* Depth 2 — RIGHT ONLY: Branching coral, rocks, and a sunken treasure chest with coins */}
      <g>
        {/* Stepped seabed rocks */}
        <R c={BLUE} h={10} w={34} x={68} y={74} />
        <R c={SKY} h={4} w={26} x={72} y={72} />

        {/* Sunken treasure chest overflowing with coins */}
        <R c={BLUE} h={11} w={22} x={82} y={66} />
        <R c={SKY} h={2} w={22} x={82} y={70} />
        <R c={WHITE} h={3} w={4} x={91} y={69} />
        {/* Open chest lid */}
        <R c={BLUE} h={4} w={24} x={81} y={60} />
        <R c={SKY} h={2} w={20} x={83} y={62} />
        {/* Overflowing pixel coins */}
        <R c={WHITE} h={2} w={4} x={85} y={64} />
        <R c={HAZE} h={2} w={4} x={90} y={63} />
        <R c={WHITE} h={2} w={4} x={95} y={64} />
        <R c={WHITE} h={2} w={3} x={77} y={76} />
        <R c={HAZE} h={2} w={3} x={106} y={77} />

        {/* Branching coral tree (distinct organic shape, not bar charts) */}
        <R c={BLUE} h={24} w={4} x={128} y={58} />
        <R c={BLUE} h={4} w={10} x={118} y={64} />
        <R c={BLUE} h={12} w={4} x={116} y={52} />
        <R c={SKY} h={3} w={4} x={116} y={50} />
        <R c={BLUE} h={4} w={12} x={132} y={60} />
        <R c={BLUE} h={14} w={4} x={142} y={48} />
        <R c={HAZE} h={2} w={4} x={142} y={46} />
        <R c={SKY} h={10} w={3} x={134} y={48} />
        <R c={WHITE} h={2} w={3} x={134} y={46} />
      </g>

      {/* Depth 2 — CENTERPIECE: Open Oyster (~180px = 45 * U wide) with striped shimmering pearl */}
      <g>
        {/* Bottom shell */}
        <R c={BLUE} h={3} w={46} x={-23} y={73} />
        <R c={BLUE} h={4} w={42} x={-21} y={76} />
        <R c={BLUE} h={3} w={34} x={-17} y={80} />
        <R c={SKY} h={2} w={38} x={-19} y={74} />
        <R c={HAZE} h={2} w={30} x={-15} y={73} />
        {/* Shell flutes */}
        {[-16, -8, 0, 8, 16].map((fx) => (
          <R c={SKY} h={3} key={fx} w={2} x={fx} y={77} />
        ))}

        {/* Striped pearl (diagonal blue stripes) */}
        <g>
          <R c={WHITE} h={12} w={10} x={-5} y={61} />
          <R c={WHITE} h={10} w={14} x={-7} y={62} />
          <R c={WHITE} h={6} w={16} x={-8} y={64} />
          {/* Diagonal blue & sky stripes across the pearl */}
          <R c={MIST} h={2} w={4} x={-6} y={63} />
          <R c={SKY} h={2} w={5} x={-5} y={65} />
          <R c={BLUE} h={2} w={6} x={-4} y={67} />
          <R c={SKY} h={2} w={5} x={-2} y={69} />
          <R c={BLUE} h={2} w={5} x={0} y={63} />
          <R c={SKY} h={2} w={5} x={2} y={65} />
          <R c={MIST} h={2} w={4} x={3} y={67} />
          {/* Shimmering specular gleam */}
          <motion.g
            animate={active ? { opacity: [0.25, 1, 0.25] } : { opacity: 0.85 }}
            transition={{
              duration: 2.8,
              repeat: active ? Infinity : 0,
              ease: (t: number) => Math.round(t * 3) / 3,
            }}
          >
            <R c={WHITE} h={2} w={4} x={-5} y={62} />
            <R c={WHITE} h={2} w={2} x={-6} y={64} />
            <R c={WHITE} h={1} w={3} x={3} y={70} />
          </motion.g>
        </g>

        {/* Top oyster shell (opens & closes gently every 6s) */}
        <motion.g
          animate={active ? { y: [0, -2 * U, 0], rotate: [0, -4, 0] } : { y: 0, rotate: 0 }}
          style={{ transformOrigin: `${-20 * U}px ${72 * U}px` }}
          transition={{
            duration: 6,
            repeat: active ? Infinity : 0,
            ease: (t: number) => Math.round(t * 4) / 4,
          }}
        >
          <R c={BLUE} h={3} w={34} x={-17} y={53} />
          <R c={BLUE} h={3} w={42} x={-21} y={56} />
          <R c={SKY} h={3} w={44} x={-22} y={59} />
          <R c={HAZE} h={2} w={38} x={-19} y={61} />
          {[-14, -6, 2, 10].map((fx) => (
            <R c={SKY} h={3} key={fx} w={2} x={fx} y={55} />
          ))}
        </motion.g>
      </g>

      {/* Bubbles rising from the oyster and fading */}
      {[
        { x: -6, y: 54, delay: 0, dur: 4.5, size: 2 },
        { x: 2, y: 52, delay: 1.5, dur: 5.2, size: 3 },
        { x: 8, y: 55, delay: 2.9, dur: 4.8, size: 2 },
      ].map((b) => (
        <motion.g
          animate={active ? { y: [0, -34 * U], opacity: [0, 1, 0.85, 0] } : { y: -12 * U, opacity: 0.7 }}
          key={`${b.x}-${b.delay}`}
          transition={{
            duration: b.dur,
            delay: b.delay,
            repeat: active ? Infinity : 0,
            ease: 'linear',
          }}
        >
          <R c={WHITE} h={b.size} w={b.size} x={b.x} y={b.y} />
          {b.size === 3 && <R c={SKY} h={1} w={1} x={b.x + 1} y={b.y + 1} />}
        </motion.g>
      ))}

      {/* Slowly sinking coins */}
      {[
        { x: 56, y: 34, delay: 0, dur: 7 },
        { x: 96, y: 28, delay: 2.6, dur: 8.5 },
      ].map((coin) => (
        <motion.g
          animate={active ? { y: [0, 22 * U], opacity: [0, 1, 1, 0] } : { y: 8 * U, opacity: 0.85 }}
          key={coin.x}
          transition={{
            duration: coin.dur,
            delay: coin.delay,
            repeat: active ? Infinity : 0,
            ease: 'linear',
          }}
        >
          <R c={BLUE} h={5} w={3} x={coin.x + 1} y={coin.y} />
          <R c={BLUE} h={3} w={5} x={coin.x} y={coin.y + 1} />
          <R c={WHITE} h={3} w={1} x={coin.x + 2} y={coin.y + 1} />
        </motion.g>
      ))}

      {/* Depth 3: Foreground seabed floor & tall swaying seaweed in front */}
      <R c={BLUE} h={5} w={520} x={-260} y={85} />
      <R c={SKY} h={1} w={48} x={-160} y={86} />
      <R c={SKY} h={1} w={64} x={-32} y={87} />
      <R c={SKY} h={1} w={52} x={88} y={86} />

      <Seaweed active={active} delay={0} height={30} x={-178} />
      <Seaweed active={active} delay={0.9} height={24} x={-64} />
      <Seaweed active={active} delay={1.6} height={26} x={48} />
      <Seaweed active={active} delay={0.5} height={32} x={164} />
    </Scene>
  )
}

/** Wrap a section to fade it in once when it scrolls into view. */
export function Reveal({
  children,
  delay = 0,
  className,
}: {
  children: ReactNode
  delay?: number
  className?: string
}) {
  const still = useReducedMotion()
  return (
    <motion.div
      className={className}
      initial={still ? false : { opacity: 0, y: 20 }}
      transition={{ duration: 0.45, delay, ease: 'easeOut' }}
      viewport={{ once: true, amount: 0.15 }}
      whileInView={{ opacity: 1, y: 0 }}
    >
      {children}
    </motion.div>
  )
}

export function PixelFooter() {
  const footerRef = useRef<HTMLElement>(null)
  const inView = useInView(footerRef, { amount: 0.05 })
  const prefersReduced = useReducedMotion()
  const [sceneWidth, setSceneWidth] = useState(1200)

  useEffect(() => {
    const el = footerRef.current
    if (!el) return
    const updateWidth = () => {
      const next = Math.round(el.getBoundingClientRect().width)
      if (next > 0) setSceneWidth(next)
    }
    updateWidth()
    const observer = new ResizeObserver(updateWidth)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const animationsActive = Boolean(inView && !prefersReduced)

  return (
    <footer
      className="mt-16 w-full overflow-hidden bg-[var(--bg-surface)]"
      ref={footerRef}
    >
      {/* TOP SCENE: PASAR HARBOR (280px) */}
      <Harbor active={animationsActive} sceneWidth={sceneWidth} />

      {/* MIDDLE: Calm white 3-column band (brand, links, synthetic demo badge) */}
      <Reveal>
        <div className="mx-auto grid w-full max-w-[1440px] grid-cols-1 gap-8 px-5 py-16 sm:px-14 sm:py-20 md:grid-cols-3 md:items-start">
          {/* Column 1: Brand */}
          <div>
            <p className="m-0 inline-flex items-center gap-3 font-[var(--font-pixel)] text-4xl font-bold tracking-wider text-[var(--text-primary)] sm:text-5xl">
              <span aria-hidden="true" className="inline-block size-4 bg-[#0099FF]" />
              <span>PERLICA</span>
            </p>
            <p className="mt-3 text-base font-medium text-[var(--text-secondary)]">
              Agents draft. People decide.
            </p>
            <p className="mt-4 font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
              Built by pemulaizintampil · Tech League 2026
            </p>
          </div>

          {/* Column 2: Links */}
          <nav
            aria-label="Footer navigation"
            className="flex flex-wrap gap-x-6 gap-y-2 md:justify-center"
          >
            <a
              className="inline-flex min-h-11 items-center text-sm font-semibold text-[#006BB8] no-underline hover:underline dark:text-[#38BDF8]"
              href="#capabilities"
            >
              Capabilities
            </a>
            <a
              className="inline-flex min-h-11 items-center text-sm font-semibold text-[#006BB8] no-underline hover:underline dark:text-[#38BDF8]"
              href="#how-it-works"
            >
              How it works
            </a>
            <Link
              className="inline-flex min-h-11 items-center text-sm font-semibold text-[#006BB8] no-underline hover:underline dark:text-[#38BDF8]"
              to="/login"
            >
              Sign in
            </Link>
            <a
              className="inline-flex min-h-11 items-center text-sm font-semibold text-[#006BB8] no-underline hover:underline dark:text-[#38BDF8]"
              href="#top"
            >
              Back to top
            </a>
          </nav>

          {/* Column 3: Synthetic demo data badge */}
          <div className="flex flex-col items-start md:items-end">
            <span className="inline-flex items-center gap-2 rounded-md border border-[#BCE6FF] bg-[#F2FAFF] px-3 py-1.5 font-[var(--font-mono)] text-xs font-semibold text-[#006BB8] dark:border-[#1E293B] dark:bg-[#0F253D] dark:text-[#38BDF8]">
              <span aria-hidden="true" className="inline-block size-2 bg-[#0099FF]" />
              <span>Synthetic demo data</span>
            </span>
            <p className="mt-2 text-xs text-[var(--text-secondary)] md:text-right">
              Sample MSME figures for preview and evaluation.
            </p>
          </div>
        </div>
      </Reveal>

      {/* BOTTOM SCENE: PEARL REEF (360px) */}
      <Reef active={animationsActive} sceneWidth={sceneWidth} />
    </footer>
  )
}

export default PixelFooter
