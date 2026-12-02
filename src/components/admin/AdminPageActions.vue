<template><Teleport v-if="target" :to="target"><div class="page-action-buttons"><slot /></div></Teleport><div v-else class="page-action-buttons"><slot /></div></template>
<script setup>
import {onMounted,ref} from 'vue'
const target=ref(null)
onMounted(()=>{if(document.getElementById('admin-page-actions'))target.value='#admin-page-actions'})
</script>
