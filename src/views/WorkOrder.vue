<template>
  <header><TopNav /></header>
  <WorkOrderBoard />
</template>
<script setup>
import TopNav from '@/components/TopNav.vue'
// Share the tested work-order feature with the original application's authenticated route.
import WorkOrderBoard from '../components/WorkOrder/modern/views/WorkOrderView.vue'
</script>
<style src="../components/WorkOrder/workorder-theme.css"></style>
