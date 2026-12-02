import {page} from '@/services/platform'
const snapshot=()=>page('profile').charts
const ok=data=>Promise.resolve({code:0,data})
export const getProfileOverview=()=>ok(page('profile'))
export const getProfileResourceMetrics=()=>ok(snapshot().gauges)
export const getProfileServiceTypeDistribution=()=>ok(snapshot().distribution)
export const getProfileResourceStability=()=>ok(snapshot().stability)
export const getProfileLoadTrend=()=>ok(snapshot().trend)
export const getProfilePeakHour=()=>ok(snapshot().peak)
export const getProfileSeasonalProfile=()=>ok(snapshot().seasonal)
export const getSeasonalCompare=()=>ok(snapshot().seasonal)
