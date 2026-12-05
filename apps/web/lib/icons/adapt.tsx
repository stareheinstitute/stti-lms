'use client'
/**
 * What every icon in the app accepts, and the two ways one is made: wrapped
 * from the Doodle set (`adapt`) or drawn here when the set has no match
 * (`drawn`). Pages never import an icon library; they import `@/lib/icons`.
 *
 * Doodle icons are single-weight line drawings that take their colour from the
 * text around them and default to 1em.
 */
import React from 'react'
import type * as Doodle from '@doodle-icons/react'

export type IconWeight = 'thin' | 'light' | 'regular' | 'bold' | 'fill' | 'duotone'

export type IconProps = Omit<React.SVGProps<SVGSVGElement>, 'ref'> & {
  size?: number | string
  /** Only `fill` changes the drawing, and only for icons with a filled form. */
  weight?: IconWeight
  mirrored?: boolean
  alt?: string
}

export type Icon = React.ForwardRefExoticComponent<IconProps & React.RefAttributes<SVGSVGElement>>

type DoodleIcon = (typeof Doodle)['Home']

function shared({ size = '1em', color, style, mirrored, alt, weight: _weight, ...rest }: IconProps) {
  const label = alt ?? rest['aria-label']
  return {
    ...rest,
    width: size,
    height: size,
    // Always an object: the Doodle components would otherwise force their own
    // inline colour over text colour classes.
    style: { ...(color ? { color } : null), ...(mirrored ? { transform: 'scaleX(-1)' } : null), ...style },
    ...(label ? { 'aria-label': label, 'aria-hidden': undefined, role: 'img' } : null),
  }
}

/** A Doodle icon under the app's icon contract. `filled` is shown for `weight="fill"`. */
export function adapt(Source: DoodleIcon, filled?: Icon): Icon {
  const Adapted = React.forwardRef<SVGSVGElement, IconProps>(function DoodleIcon(props, ref) {
    if (filled && props.weight === 'fill') return React.createElement(filled, { ...props, ref })
    const { width, height: _height, strokeWidth: _strokeWidth, ...attributes } = shared(props)
    const Component = Source as React.ComponentType<any>
    return <Component {...attributes} size={width} ref={ref} />
  })
  return Adapted
}

/** An icon drawn on a 24px grid in the same hand as the set. `solid` fills the shapes. */
export function drawn(children: React.ReactNode, { solid = false }: { solid?: boolean } = {}): Icon {
  return React.forwardRef<SVGSVGElement, IconProps>(function DrawnIcon(props, ref) {
    return (
      <svg
        viewBox="0 0 24 24"
        fill={solid ? 'currentColor' : 'none'}
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        {...shared(props)}
        strokeWidth={1.7}
        ref={ref}
      >
        {children}
      </svg>
    )
  })
}

/** Any icon with a line struck through it, for the "off" forms the set lacks. */
export function struck(Base: Icon): Icon {
  return React.forwardRef<SVGSVGElement, IconProps>(function StruckIcon({ size = '1em', className, style, ...rest }, ref) {
    return (
      <span className={className} style={{ display: 'inline-flex', position: 'relative', flexShrink: 0, ...style }}>
        <Base {...rest} size={size} ref={ref} />
        <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true" style={{ position: 'absolute', inset: 0 }}>
          <path d="M3.4 3.1 C9 8.8 15.2 15.1 20.8 20.9" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" />
        </svg>
      </span>
    )
  })
}

/** A company's own logo (from Simple Icons) under the app's icon contract. */
export function brand(Logo: React.ComponentType<any>): Icon {
  return React.forwardRef<SVGSVGElement, IconProps>(function BrandIcon(props, ref) {
    const { width, height: _height, strokeWidth: _strokeWidth, ...attributes } = shared(props)
    return <Logo aria-hidden="true" {...attributes} color={props.color ?? 'currentColor'} size={width} ref={ref} />
  })
}
