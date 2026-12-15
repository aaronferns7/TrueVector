import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import Cockpit, { type CockpitHandle } from './Cockpit'
import FlightStory, { type StoryHandle } from './FlightStory'
import Results from './Results'
import { Mark, SourceIcon } from '../ui/icons'
import type { SourceId } from '../data/scenario'
import './landing.css'

gsap.registerPlugin(ScrollTrigger)

/** Splits text into words that fade up from blurred to sharp (one word at a time). */
function Words({ text, className = '' }: { text: string; className?: string }) {
  return (
    <span className={className}>
      {text.split(' ').map((w, i) => (
        <span key={i} className="w" style={{ ['--i' as string]: i }}>
          {w}{' '}
        </span>
      ))}
    </span>
  )
}

const SOURCES_INFO: { id: SourceId; name: string; good: string; fails: string; trust: number }[] = [
  { id: 'gps', name: 'GPS', good: 'Precise, global position when the signal is honest.', fails: 'Jammed (no signal) or spoofed (a convincing fake signal).', trust: 0.95 },
  { id: 'ins', name: 'Inertial (INS)', good: 'Always on and can’t be jammed. Smooth, fast motion.', fails: 'Small errors add up. Drifts further every minute without help.', trust: 0.9 },
  { id: 'magnav', name: 'Magnetic (MagNav)', good: 'Matches the Earth’s magnetic anomalies against a map. Can’t be jammed.', fails: 'Over flat magnetic ground the map has nothing to match.', trust: 0.8 },
  { id: 'vision', name: 'Vision', good: 'Recognises ground features to fix position.', fails: 'At night, in cloud or over featureless terrain.', trust: 0.85 },
  { id: 'terrain', name: 'Terrain', good: 'Compares measured ground height with an elevation map.', fails: 'Over flat ground, where every place looks the same.', trust: 0.6 },
]

export default function Landing() {
  const root = useRef<HTMLDivElement>(null)
  const cockpit = useRef<CockpitHandle>(null)
  const story = useRef<StoryHandle>(null)

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const lenis = reduce ? null : new Lenis({ duration: 1.15, smoothWheel: true })
    let raf = 0
    if (lenis) {
      lenis.on('scroll', ScrollTrigger.update)
      const loop = (t: number) => {
        lenis.raf(t)
        raf = requestAnimationFrame(loop)
      }
      raf = requestAnimationFrame(loop)
    }
    document.documentElement.classList.add('is-ready')

    const ctx = gsap.context(() => {
      cockpit.current?.update(0)
      story.current?.update(0)

      // hero: pinned while the cockpit tells the story
      ScrollTrigger.create({
        trigger: '.hero',
        start: 'top top',
        end: 'bottom bottom',
        scrub: true,
        onUpdate: (st) => {
          cockpit.current?.update(st.progress)
          root.current?.style.setProperty('--hero-p', st.progress.toFixed(3))
        },
      })

      // generic reveals
      gsap.utils.toArray<HTMLElement>('[data-reveal]').forEach((el) => {
        gsap.fromTo(el, { opacity: 0, y: 28, filter: 'blur(8px)' }, {
          opacity: 1, y: 0, filter: 'blur(0px)', duration: reduce ? 0 : 1, ease: 'expo.out',
          scrollTrigger: { trigger: el, start: 'top 85%' },
        })
      })

      // the one-line idea: words light up as you scroll
      gsap.fromTo('.idea .w', { opacity: 0.12, filter: 'blur(4px)' }, {
        opacity: 1, filter: 'blur(0px)', stagger: 0.12, ease: 'none',
        scrollTrigger: { trigger: '.idea', start: 'top 65%', end: 'bottom 55%', scrub: true },
      })

      // five sources: horizontal travel while pinned
      const inner = document.querySelector<HTMLElement>('.sources-inner')
      if (inner && !reduce) {
        gsap.to(inner, {
          x: () => -(inner.scrollWidth - window.innerWidth),
          ease: 'none',
          scrollTrigger: { trigger: '.sources', start: 'top top', end: () => `+=${inner.scrollWidth - window.innerWidth}`, pin: true, scrub: 0.6, invalidateOnRefresh: true },
        })
      }

      // architecture lines draw themselves
      gsap.fromTo('.arch .flow', { strokeDashoffset: 1 }, {
        strokeDashoffset: 0, ease: 'none', stagger: 0.05,
        scrollTrigger: { trigger: '.arch', start: 'top 75%', end: 'center 50%', scrub: true },
      })

      // flight story: pinned, scroll drives replay time
      ScrollTrigger.create({
        trigger: '.story-wrap',
        start: 'top top',
        end: '+=320%',
        pin: !reduce,
        scrub: true,
        onUpdate: (st) => story.current?.update(st.progress),
        onLeave: () => story.current?.update(1),
      })
      if (reduce) story.current?.update(1)

      // results chart draws in
      gsap.fromTo('.results-chart .series', { strokeDashoffset: 1 }, {
        strokeDashoffset: 0, duration: reduce ? 0 : 2.4, ease: 'power2.out', stagger: 0.15,
        scrollTrigger: { trigger: '.results-chart', start: 'top 75%' },
      })
    }, root)

    return () => {
      ctx.revert()
      cancelAnimationFrame(raf)
      lenis?.destroy()
    }
  }, [])

  // subtle mouse parallax on the cockpit
  const onMove = (e: React.MouseEvent) => {
    const x = e.clientX / window.innerWidth - 0.5, y = e.clientY / window.innerHeight - 0.5
    root.current?.style.setProperty('--mx', x.toFixed(3))
    root.current?.style.setProperty('--my', y.toFixed(3))
  }

  return (
    <div className="landing" ref={root} onMouseMove={onMove}>
      <header className="lnav">
        <a href="#" className="brand" onClick={(e) => { e.preventDefault(); window.scrollTo({ top: 0 }) }}>
          <Mark size={26} /> TrueVector
        </a>
        <nav>
          <a href="#problem" onClick={(e) => { e.preventDefault(); document.getElementById('problem')?.scrollIntoView({ behavior: 'smooth' }) }}>Problem</a>
          <a href="#how" onClick={(e) => { e.preventDefault(); document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' }) }}>How it works</a>
          <a href="#story" onClick={(e) => { e.preventDefault(); document.getElementById('story')?.scrollIntoView({ behavior: 'smooth' }) }}>Flight story</a>
          <a href="#/fly" className="btn btn-sm">Launch flight demo</a>
        </nav>
      </header>

      {/* HERO */}
      <section className="hero">
        <div className="hero-sticky">
          <div className="hero-copy">
            <div className="eyebrow"><i /> Adaptive-trust navigation</div>
            <h1 className="wordmark">TrueVector</h1>
            <p className="tagline"><Words text="When GPS lies, TrueVector doesn’t." /></p>
            <p className="lede">
              Adaptive-trust navigation that fuses magnetic, visual and terrain fixes, catches spoofing, and tells the pilot exactly how sure it is.
            </p>
            <div className="cta-row">
              <a href="#/fly" className="btn">Launch flight demo</a>
              <a href="#problem" className="btn btn-ghost" onClick={(e) => { e.preventDefault(); document.getElementById('problem')?.scrollIntoView({ behavior: 'smooth' }) }}>How it works</a>
            </div>
          </div>
          <div className="hero-visual">
            <div className="cockpit-wrap"><Cockpit ref={cockpit} /></div>
          </div>
          <div className="scroll-hint"><span />Scroll to fly</div>
        </div>
      </section>

      {/* PROBLEM */}
      <section className="sec" id="problem">
        <div className="sec-head" data-reveal>
          <span className="kicker">The problem</span>
          <h2>GPS is a single point of failure.</h2>
          <p>Aircraft lean on GPS for position. When it fails, it can fail loudly or quietly, and from the cockpit the quiet failure looks like everything is fine.</p>
        </div>
        <div className="cards3">
          <article className="card" data-reveal>
            <div className="card-ico sev-caution"><SourceIcon id="gps" size={26} /></div>
            <h3>Jamming</h3>
            <p>Noise drowns out the satellite signal. GPS goes silent, and anything that depends on it loses position.</p>
          </article>
          <article className="card" data-reveal>
            <div className="card-ico sev-alert"><SourceIcon id="gps" size={26} /></div>
            <h3>Spoofing</h3>
            <p>A fake signal looks real and drags the reported position slowly off course. Nothing goes silent, so nothing looks wrong.</p>
          </article>
          <article className="card" data-reveal>
            <div className="card-ico"><SourceIcon id="vision" size={26} /></div>
            <h3>Why pilots can’t tell</h3>
            <p>Most systems give each sensor a fixed weight. They have no way to notice that one source has started lying.</p>
          </article>
        </div>
      </section>

      {/* IDEA */}
      <section className="idea">
        <p><Words text="Trust isn’t fixed. Each sensor earns it, every second." /></p>
      </section>

      {/* FIVE SOURCES */}
      <section className="sources" id="how">
        <div className="sources-inner">
          <div className="sources-intro">
            <span className="kicker">Five sources</span>
            <h2>Every sensor is good at something, and fails somewhere.</h2>
            <p>TrueVector listens to all five and keeps asking two questions: can this sensor work here, and does it agree with the others?</p>
          </div>
          <div className="sources-track">
            {SOURCES_INFO.map((s, i) => (
              <article key={s.id} className="src-card">
                <div className="src-top">
                  <span className="src-ico"><SourceIcon id={s.id} size={30} /></span>
                  <span className="num src-n">0{i + 1}</span>
                </div>
                <h3>{s.name}</h3>
                <div className="src-row"><span className="src-k sev-text-ok">Good at</span><p>{s.good}</p></div>
                <div className="src-row"><span className="src-k sev-text-caution">Fails when</span><p>{s.fails}</p></div>
                <div className="src-bar"><span>Typical trust</span><span className="bar"><i style={{ width: `${s.trust * 100}%` }} /></span></div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ARCHITECTURE */}
      <section className="sec arch">
        <div className="sec-head" data-reveal>
          <span className="kicker">How the trust engine decides</span>
          <h2>Five layers, one honest answer.</h2>
          <p>Measurements flow through adapters into the fusion filter. The trust engine scales each source by its context and consistency, and the integrity monitor tells the pilot what changed.</p>
        </div>
        <Architecture />
      </section>

      {/* FLIGHT STORY */}
      <section className="story-wrap" id="story">
        <div className="story-head">
          <span className="kicker">One flight, start to finish</span>
          <h2>Scroll to replay the demo flight.</h2>
        </div>
        <FlightStory ref={story} />
      </section>

      {/* RESULTS */}
      <section className="sec">
        <div className="sec-head" data-reveal>
          <span className="kicker">Results</span>
          <h2>Four systems, one flight.</h2>
          <p>Position error over the whole replay. INS alone drifts away, fixed weights follow the spoofed GPS, and adaptive trust stays close to the true path.</p>
        </div>
        <Results />
      </section>

      {/* REAL VS SIMULATED */}
      <section className="sec">
        <div className="sec-head" data-reveal>
          <span className="kicker">Honesty first</span>
          <h2>What’s real, and what’s simulated.</h2>
        </div>
        <div className="cols2">
          <div className="card" data-reveal>
            <h3 className="sev-text-ok">Real in the prototype</h3>
            <ul className="ticks">
              <li>The aircraft flight and its magnetometer readings</li>
              <li>The magnetic anomaly map</li>
              <li>GPS truth for the flight</li>
              <li>The fusion and trust logic</li>
              <li>The four-way comparison</li>
            </ul>
          </div>
          <div className="card" data-reveal>
            <h3 className="sev-text-caution">Simulated for now</h3>
            <ul className="ticks">
              <li>INS drift</li>
              <li>Visual and terrain fixes</li>
              <li>GPS jamming and spoofing (always simulated in research, for safety and legal reasons)</li>
              <li>This web app’s replay, until the team’s results are plugged in</li>
            </ul>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="final">
        <div data-reveal className="final-inner">
          <Mark size={84} />
          <h2>See it fly.</h2>
          <p>Watch TrueVector catch a spoof on a replayed flight, and explore the terrain yourself.</p>
          <a href="#/fly" className="btn btn-lg">Launch flight demo</a>
        </div>
      </section>
      <footer className="foot">
        <span>TrueVector · adaptive-trust navigation prototype</span>
        <span className="muted">Demo replay uses simulated data.</span>
      </footer>
    </div>
  )
}

function Architecture() {
  const sensors: SourceId[] = ['gps', 'ins', 'magnav', 'vision', 'terrain']
  const stages = [
    { x: 330, label: 'Adapters', sub: 'clean measurements' },
    { x: 540, label: 'EKF fusion', sub: 'best estimate' },
    { x: 750, label: 'Trust engine', sub: 'context × consistency' },
    { x: 960, label: 'Integrity monitor', sub: 'status and alerts' },
  ]
  const ys = sensors.map((_, i) => 70 + i * 80)
  return (
    <div className="arch-wrap" data-reveal>
      <svg viewBox="0 0 1160 420" className="arch-svg">
        {ys.map((y, i) => (
          <path key={i} className="flow" pathLength={1} d={`M150,${y} C240,${y} 240,210 ${stages[0].x - 70},210`} />
        ))}
        {stages.slice(0, -1).map((s, i) => (
          <path key={i} className="flow" pathLength={1} d={`M${s.x + 70},210 L${stages[i + 1].x - 70},210`} />
        ))}
        <path className="flow" pathLength={1} d={`M${stages[3].x + 70},210 L1130,210`} />
        {/* pulses */}
        {ys.map((y, i) => (
          <circle key={i} r="4.5" className={`pulse ${i === 0 ? 'pulse-bad' : ''}`}>
            <animateMotion dur={`${2.6 + i * 0.3}s`} repeatCount="indefinite" path={`M150,${y} C240,${y} 240,210 ${stages[0].x - 70},210 L${i === 0 ? stages[2].x - 72 : 1130},210`} />
          </circle>
        ))}
        {sensors.map((id, i) => (
          <g key={id} transform={`translate(30 ${ys[i] - 26})`}>
            <rect width="120" height="52" rx="14" className={`node ${id === 'gps' ? 'node-bad' : ''}`} />
            <foreignObject x="12" y="13" width="26" height="26"><div className={`arch-ico ${id === 'gps' ? 'sev-text-alert' : ''}`}><SourceIcon id={id} size={24} /></div></foreignObject>
            <text x="46" y="32" className="node-t">{id === 'magnav' ? 'MagNav' : id === 'gps' ? 'GPS' : id === 'ins' ? 'INS' : id[0].toUpperCase() + id.slice(1)}</text>
          </g>
        ))}
        {stages.map((s, i) => (
          <g key={s.label} transform={`translate(${s.x - 70} 160)`}>
            <rect width="140" height="100" rx="18" className={`node ${i === 2 ? 'node-key' : ''}`} />
            <text x="70" y="46" textAnchor="middle" className="node-t big">{s.label}</text>
            <text x="70" y="70" textAnchor="middle" className="node-s">{s.sub}</text>
          </g>
        ))}
        <g transform={`translate(${stages[2].x - 92} 196)`} className="block-x">
          <circle r="13" />
          <path d="M-5,-5 L5,5 M5,-5 L-5,5" />
        </g>
        <text x={stages[2].x - 92} y="300" textAnchor="middle" className="node-s bad">spoofed GPS blocked</text>
        <text x="1130" y="196" textAnchor="end" className="node-s">pilot display</text>
      </svg>
    </div>
  )
}
