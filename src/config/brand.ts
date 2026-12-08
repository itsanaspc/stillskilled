import icon from '../assets/mark.svg'
import wordmarkLight from '../assets/wordmark-light.svg'
import wordmarkDark from '../assets/wordmark-dark.svg'
import { brandCopy } from './brandCopy'

export const brand = {
  ...brandCopy,
  logos: { icon, wordmarkLight, wordmarkDark },
} as const
