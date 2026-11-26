<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  ticket: { type: Object, default: null },
  t: { type: Object, required: true },
})

const emit = defineEmits(['close'])
const dialogRef = ref(null)

let pressedOutside = false

function isOutsideDialog(e, dialog) {
  const r = dialog.getBoundingClientRect()
  return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
}

function handlePointerDown(e) {
  if (!('closedBy' in HTMLDialogElement.prototype) && dialogRef.value) {
    pressedOutside = isOutsideDialog(e, dialogRef.value)
  }
}

function handlePointerUp(e) {
  if (!('closedBy' in HTMLDialogElement.prototype) && dialogRef.value) {
    if (pressedOutside && isOutsideDialog(e, dialogRef.value)) {
      dialogRef.value.close()
    }
    pressedOutside = false
  }
}

function handleClose() {
  if (dialogRef.value) {
    dialogRef.value.returnValue = ''
  }
  emit('close')
}

function closeModal() {
  if (dialogRef.value?.open) {
    dialogRef.value.close()
  }
}

watch(
  () => props.ticket,
  (val) => {
    const dlg = dialogRef.value
    if (!dlg) return
    if (val && !dlg.open) {
      dlg.showModal()
    } else if (!val && dlg.open) {
      dlg.close()
    }
  },
)

onMounted(() => {
  if (props.ticket && dialogRef.value && !dialogRef.value.open) {
    dialogRef.value.showModal()
  }
})

onBeforeUnmount(() => {
  if (dialogRef.value?.open) {
    dialogRef.value.close()
  }
})
</script>

<template>
  <dialog
    ref="dialogRef"
    closedby="any"
    aria-labelledby="ticket-modal-title"
    @close="handleClose"
    @pointerdown="handlePointerDown"
    @pointerup="handlePointerUp"
  >
    <template v-if="ticket">
      <div class="dialog-head">
        <div>
          <span class="badge">{{ ticket.ticket_id }}</span>
          <span class="badge" style="margin-left: 0.4rem">{{ ticket.category }}</span>
          <span v-if="ticket.subcategory" class="badge" style="margin-left: 0.4rem">
            {{ ticket.subcategory }}
          </span>
          <h1 id="ticket-modal-title" style="margin-top: 0.5rem">{{ ticket.title }}</h1>
        </div>
        <button type="button" class="btn sm" autofocus @click="closeModal">{{ t.modal.close }}</button>
      </div>

      <div class="panel-body">
        <div>
          <strong>{{ t.modal.symptomDesc }}</strong>
          <p style="margin: 0.35rem 0 0">{{ ticket.description }}</p>
        </div>

        <div>
          <strong>{{ t.modal.rootCause }}</strong>
          <p style="margin: 0.35rem 0 0">{{ ticket.root_cause }}</p>
        </div>

        <div>
          <strong>{{ t.modal.resolution }}</strong>
          <p style="margin: 0.35rem 0 0">{{ ticket.resolution }}</p>
        </div>

        <div class="alert warn">
          {{ t.modal.disclaimer }}
        </div>
      </div>
    </template>
  </dialog>
</template>
