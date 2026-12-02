import {page,refresh} from '@/services/platform'
import {summarizeSnapshot} from '../composables/workorderModel'
export async function fetchWorkorderSnapshot(){await refresh('workorder');return summarizeSnapshot(page('workorder'))}
