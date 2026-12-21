import { useEffect, useMemo, useRef } from 'react'
import { useThree } from '@react-three/fiber'
import {
  ClampToEdgeWrapping, DataTexture, LinearFilter, RepeatWrapping,
  ShaderMaterial, SRGBColorSpace, Texture, TextureLoader, Vector3,
} from 'three'

const earthVertex = `
varying vec2 earthUV;
varying vec3 normalInView;
void main() {
  earthUV = uv;
  normalInView = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`

const earthFragment = `
uniform sampler2D dayMap;
uniform sampler2D nightMap;
uniform sampler2D cloudMap;
uniform vec3 keyLight;
uniform vec3 rimLight;
varying vec2 earthUV;
varying vec3 normalInView;

float lightRadiance(vec2 sampleUV) {
  vec3 lightPixel = texture2D(nightMap, sampleUV).rgb;
  // Black Marble's source basemap is blue. Warm emission is the city signal.
  return max(0.0, lightPixel.r - max(0.013, lightPixel.b * 0.64));
}

void main() {
  vec3 normal = normalize(normalInView);
  float sun = dot(normal, keyLight);
  float illumination = smoothstep(0.42, 0.97, sun);
  float towardsEye = max(0.0, normal.z);
  float limb = 1.0 - towardsEye;
  vec3 albedo = texture2D(dayMap, earthUV).rgb;

  float water = smoothstep(0.004, 0.028, albedo.b - max(albedo.r, albedo.g));
  float terrain = dot(albedo, vec3(0.24, 0.59, 0.17));
  vec3 land = albedo * vec3(0.057, 0.084, 0.13) + terrain * vec3(0.018, 0.045, 0.115);
  vec3 sea = vec3(0.0009, 0.0040, 0.014) + albedo * vec3(0.16, 0.32, 0.58);
  vec3 shoreLight = albedo * vec3(0.11, 0.22, 0.40);
  vec3 sunlight = albedo * vec3(0.80, 0.59, 0.42);
  vec3 color = mix(land, sea, water) * (0.86 + 0.14 * towardsEye);
  color += mix(sunlight, shoreLight, water) * illumination;

  float radiance = lightRadiance(earthUV);
  vec2 spread = max(vec2(0.00055, 0.0011), fwidth(earthUV) * 0.85);
  float lightGlow = (
    lightRadiance(earthUV + vec2(spread.x, 0.0)) +
    lightRadiance(earthUV - vec2(spread.x, 0.0)) +
    lightRadiance(earthUV + vec2(0.0, spread.y)) +
    lightRadiance(earthUV - vec2(0.0, spread.y))
  ) * 0.25;
  float lamps = pow(radiance, 0.82) * mix(2.82, 1.15, illumination);
  color += lamps * mix(vec3(1.0, 0.38, 0.085), vec3(1.0, 0.72, 0.40), smoothstep(0.04, 0.60, radiance));
  color += vec3(1.0, 0.27, 0.045) * pow(lightGlow, 0.85) * 0.41;

  vec2 cloudUV = vec2(earthUV.x + 0.009, earthUV.y);
  float cloud = smoothstep(0.18, 0.96, texture2D(cloudMap, cloudUV).r);
  float shadow = smoothstep(0.20, 0.90, texture2D(cloudMap, cloudUV + vec2(-0.0019, 0.0017)).r);
  color *= 1.0 - max(0.0, shadow - cloud) * 0.16;
  vec3 cloudColor = mix(vec3(0.022, 0.050, 0.103), vec3(0.55, 0.39, 0.31), illumination);
  color = mix(color, cloudColor, cloud * (0.32 + illumination * 0.24));

  float warm = pow(max(0.0, dot(normal, rimLight)), 7.0);
  vec3 haze = mix(vec3(0.004, 0.13, 0.83), vec3(0.96, 0.34, 0.11), warm);
  color += haze * (pow(limb, 5.0) * 0.23 + pow(limb, 16.0) * 0.56);
  color += vec3(0.006, 0.018, 0.055) * pow(limb, 2.3) * (0.28 + illumination);
  color /= 1.0 + color * 0.13;
  gl_FragColor = vec4(color, 1.0);
  #include <colorspace_fragment>
}
`

const haloVertex = `
varying vec2 positionOnHalo;
void main() {
  positionOnHalo = position.xy;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`

const haloFragment = `
varying vec2 positionOnHalo;
void main() {
  float radius = length(positionOnHalo);
  float distanceToLimb = abs(radius - 1.001);
  float warm = pow(max(0.0, dot(normalize(positionOnHalo), vec2(0.735, 0.678))), 11.0);
  float brightness = 0.66 + 0.34 * smoothstep(-0.9, 0.85, positionOnHalo.y);
  vec3 blue = vec3(0.017, 0.34, 1.0);
  vec3 orange = vec3(1.0, 0.40, 0.115);
  vec3 tint = mix(blue, orange, warm * 0.94);
  float sharp = exp(-distanceToLimb * 350.0);
  float scattering = exp(-distanceToLimb * (111.0 - warm * 41.0));
  float falloff = exp(-distanceToLimb * 37.0);
  float alpha = (sharp * 0.84 + scattering * 0.54 + falloff * 0.19) * brightness;
  alpha *= 1.0 - smoothstep(1.075, 1.14, radius);
  tint = mix(tint, vec3(1.0, 0.85, 0.69), warm * sharp * 0.46);
  gl_FragColor = vec4(tint, min(1.0, alpha));
  #include <colorspace_fragment>
}
`

const assets = `${import.meta.env.BASE_URL}earth/`

function blankTexture(color: [number, number, number, number]) {
  const texture = new DataTexture(new Uint8Array(color), 1, 1)
  texture.minFilter = LinearFilter
  texture.magFilter = LinearFilter
  texture.colorSpace = SRGBColorSpace
  texture.needsUpdate = true
  return texture
}

export function Earth() {
  const { gl, invalidate } = useThree()
  const material = useRef<ShaderMaterial>(null)
  const uniforms = useMemo(() => ({
    dayMap: { value: blankTexture([8, 25, 52, 255]) as Texture },
    nightMap: { value: blankTexture([0, 0, 0, 255]) as Texture },
    cloudMap: { value: blankTexture([0, 0, 0, 255]) as Texture },
    keyLight: { value: new Vector3(0.77, 0.65, -0.38).normalize() },
    rimLight: { value: new Vector3(0.735, 0.678, 0.04).normalize() },
  }), [])
  useEffect(() => {
    const textureLoader = new TextureLoader()
    const textures: Texture[] = []
    let active = true
    let fullDayLoaded = false
    function load(file: string, target: keyof Pick<typeof uniforms, 'dayMap' | 'nightMap' | 'cloudMap'>, preview = false) {
      const texture = textureLoader.load(`${assets}${file}`, (result) => {
        if (!active || !material.current || (preview && fullDayLoaded)) return
        if (target === 'dayMap' && !preview) fullDayLoaded = true
        result.colorSpace = target === 'cloudMap' ? '' : SRGBColorSpace
        result.wrapS = RepeatWrapping
        result.wrapT = ClampToEdgeWrapping
        result.anisotropy = Math.min(8, gl.capabilities.getMaxAnisotropy())
        result.needsUpdate = true
        material.current.uniforms[target].value = result
        invalidate()
      })
      textures.push(texture)
    }
    load('day-preview.webp', 'dayMap', true)
    load('day.webp', 'dayMap')
    load('night.webp', 'nightMap')
    load('clouds.webp', 'cloudMap')
    return () => {
      active = false
      for (const texture of textures) texture.dispose()
    }
  }, [gl, invalidate, uniforms])
  return (
    <mesh>
      <sphereGeometry args={[1, 144, 96]} />
      <shaderMaterial ref={material} uniforms={uniforms} vertexShader={earthVertex} fragmentShader={earthFragment} toneMapped={false} />
    </mesh>
  )
}

export function Atmosphere() {
  return (
    <mesh position={[0, 0, -1.01]} renderOrder={1}>
      <planeGeometry args={[2.29, 2.29]} />
      <shaderMaterial vertexShader={haloVertex} fragmentShader={haloFragment} transparent depthWrite={false} toneMapped={false} />
    </mesh>
  )
}
