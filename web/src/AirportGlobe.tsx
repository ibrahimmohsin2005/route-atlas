import {useEffect, useRef} from 'react'
import type {Airport} from './types'

const radians = Math.PI / 180

export function formatCoordinate(value: number, positive: string, negative: string) {
  return Math.abs(value).toFixed(4) + '° ' + (value < 0 ? negative : positive)
}

export default function AirportGlobe({airport}: {airport: Airport}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    if (!context) return
    const image = new Image()
    image.onload = () => {
      const source = document.createElement('canvas')
      source.width = image.naturalWidth
      source.height = image.naturalHeight
      const sourceContext = source.getContext('2d')
      if (!sourceContext) return
      sourceContext.drawImage(image, 0, 0)
      const pixels = sourceContext.getImageData(0, 0, source.width, source.height).data
      const size = context.canvas.width
      const globe = context.createImageData(size, size)
      const latitude = airport.lat * radians
      const longitude = airport.lon * radians
      const sinLat = Math.sin(latitude)
      const cosLat = Math.cos(latitude)
      for (let row = 0; row < size; row++) {
        const north = 1 - (row + .5) * 2 / size
        for (let column = 0; column < size; column++) {
          const east = (column + .5) * 2 / size - 1
          const radial = east * east + north * north
          if (radial >= 1) continue
          // Inverse orthographic projection, centered on the airport with north up.
          const front = Math.sqrt(1 - radial)
          const lat = Math.asin(Math.max(-1, Math.min(1, front * sinLat + north * cosLat)))
          const lon = longitude + Math.atan2(east, front * cosLat - north * sinLat)
          const u = ((lon / (2 * Math.PI) + .5) % 1 + 1) % 1
          const v = .5 - lat / Math.PI
          const input = 4 * (Math.min(source.height - 1, Math.floor(v * source.height)) * source.width + Math.floor(u * source.width))
          const output = 4 * (row * size + column)
          const light = .62 + .38 * front
          globe.data[output] = pixels[input] * light
          globe.data[output + 1] = pixels[input + 1] * light
          globe.data[output + 2] = pixels[input + 2] * light
          globe.data[output + 3] = Math.min(255, (1 - Math.sqrt(radial)) * size * 128)
        }
      }
      context.putImageData(globe, 0, 0)
    }
    image.src = `${import.meta.env.BASE_URL}earth/day-preview.webp`
    return () => {image.onload = null}
  }, [airport.lat, airport.lon])

  return <div className="airport-regional" aria-hidden="true">
    <canvas ref={canvas} width={600} height={600}/>
  </div>
}
