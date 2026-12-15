import { Suspense, lazy, useEffect, useState } from 'react'

const Landing = lazy(() => import('./landing/Landing'))
const NavView = lazy(() => import('./nav/NavView'))

const route = () => (window.location.hash.startsWith('#/fly') ? 'fly' : 'home')

export default function App() {
  const [r, setR] = useState(route)
  useEffect(() => {
    const on = () => {
      setR(route())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return (
    <Suspense fallback={null}>
      {r === 'fly' ? <NavView onExit={() => (window.location.hash = '')} /> : <Landing />}
    </Suspense>
  )
}
