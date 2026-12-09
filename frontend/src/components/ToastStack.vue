<script setup lang="ts">
import { useUiStore, type ToastType } from '@/stores/ui'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()

const ICONS: Record<ToastType, string> = {
  info: 'info',
  success: 'check',
  warning: 'warning',
  error: 'warning',
}
</script>

<template>
  <Teleport to="body">
    <div class="toast-stack">
      <TransitionGroup name="toast">
        <div
          v-for="toast in ui.toasts"
          :key="toast.id"
          class="toast"
          :class="toast.type"
          @click="ui.dismiss(toast.id)"
        >
          <AppIcon :name="ICONS[toast.type]" :size="16" />
          <span>{{ toast.text }}</span>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toast-stack {
  position: fixed;
  right: 22px;
  bottom: 22px;
  z-index: 200;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-end;
  pointer-events: none;
}
.toast {
  pointer-events: auto;
  display: flex;
  align-items: center;
  gap: 9px;
  max-width: 360px;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: rgba(18, 25, 37, 0.96);
  color: var(--text);
  font-size: 12.5px;
  box-shadow: var(--shadow);
  cursor: pointer;
  backdrop-filter: blur(12px);
}
.toast.info {
  border-color: rgba(86, 162, 255, 0.3);
  color: #cfe4ff;
}
.toast.success {
  border-color: rgba(24, 201, 138, 0.32);
  color: #bff4e0;
}
.toast.warning {
  border-color: rgba(244, 201, 107, 0.34);
  color: #ffe9b6;
}
.toast.error {
  border-color: rgba(255, 77, 94, 0.36);
  color: #ffd0d5;
}

.toast-enter-active,
.toast-leave-active {
  transition: all 0.22s ease;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.97);
}
</style>
