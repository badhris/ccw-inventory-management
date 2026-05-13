<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen" class="modal-overlay" @click="close">
        <div class="modal-container approval-modal" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ t('restocking.approvalTitle') }}</h3>
            <button class="close-button" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <!-- Summary -->
            <div class="approval-summary">
              <div class="summary-item">
                <span class="label">{{ t('restocking.totalItems') }}:</span>
                <span class="value">{{ recommendations.length }}</span>
              </div>
              <div class="summary-item total">
                <span class="label">{{ t('restocking.totalCost') }}:</span>
                <span class="value cost">{{ formatCurrency(totalCost) }}</span>
              </div>
            </div>

            <!-- Items List -->
            <div class="items-preview">
              <h4>{{ t('restocking.itemsToOrder') }}</h4>
              <div class="items-list">
                <div v-for="rec in recommendations" :key="rec.item_id" class="item-row">
                  <span class="item-sku">{{ rec.sku }}</span>
                  <span class="item-name">{{ rec.item_name }}</span>
                  <span class="item-qty">Qty: {{ rec.suggested_quantity }}</span>
                  <span class="item-cost">{{ formatCurrency(rec.total_cost) }}</span>
                </div>
              </div>
            </div>

            <!-- Delivery Date -->
            <div class="form-group">
              <label>{{ t('restocking.expectedDelivery') }} <span class="required">*</span></label>
              <input
                v-model="deliveryDate"
                type="date"
                :min="minDate"
                class="form-input"
                required
              />
            </div>

            <!-- Notes -->
            <div class="form-group">
              <label>{{ t('restocking.notes') }} <span class="optional">({{ t('common.optional') }})</span></label>
              <textarea
                v-model="notes"
                :placeholder="t('restocking.notesPlaceholder')"
                class="form-textarea"
                rows="3"
              ></textarea>
            </div>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" @click="close">
              {{ t('common.cancel') }}
            </button>
            <button
              class="btn-primary"
              @click="approve"
              :disabled="!deliveryDate"
            >
              {{ t('restocking.confirmOrders') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useI18n } from '../composables/useI18n'

const { t, currentCurrency } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  recommendations: {
    type: Array,
    default: () => []
  },
  totalCost: Number
})

const emit = defineEmits(['close', 'approve'])

const deliveryDate = ref('')
const notes = ref('')

const minDate = computed(() => {
  const today = new Date()
  today.setDate(today.getDate() + 1)
  return today.toISOString().split('T')[0]
})

const formatCurrency = (amount) => {
  if (currentCurrency.value === 'JPY') {
    return `¥${(amount * 150).toLocaleString('ja-JP')}`
  }
  return `$${amount.toLocaleString('en-US', { maximumFractionDigits: 2 })}`
}

const close = () => {
  emit('close')
}

const approve = () => {
  if (!deliveryDate.value) return

  emit('approve', {
    deliveryDate: deliveryDate.value,
    notes: notes.value
  })

  // Reset form
  deliveryDate.value = ''
  notes.value = ''
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 700px;
  width: 100%;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: #0f172a;
  margin: 0;
}

.close-button {
  background: none;
  border: none;
  cursor: pointer;
  color: #64748b;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  transition: all 0.2s;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem;
}

.approval-summary {
  background: #f8fafc;
  border-radius: 8px;
  padding: 1rem;
  display: flex;
  justify-content: space-between;
  margin-bottom: 1.5rem;
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.summary-item.total {
  align-items: flex-end;
}

.summary-item .label {
  font-size: 0.875rem;
  color: #64748b;
  font-weight: 500;
}

.summary-item .value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.summary-item .value.cost {
  color: #3b82f6;
}

.items-preview {
  margin-bottom: 1.5rem;
}

.items-preview h4 {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 0.75rem;
}

.items-list {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  max-height: 300px;
  overflow-y: auto;
}

.item-row {
  display: grid;
  grid-template-columns: 120px 1fr 100px 100px;
  gap: 1rem;
  padding: 0.75rem 1rem;
  border-bottom: 1px solid #e2e8f0;
  align-items: center;
}

.item-row:last-child {
  border-bottom: none;
}

.item-sku {
  font-weight: 600;
  color: #0f172a;
  font-size: 0.875rem;
}

.item-name {
  color: #475569;
  font-size: 0.875rem;
}

.item-qty {
  font-size: 0.875rem;
  color: #64748b;
  text-align: right;
}

.item-cost {
  font-weight: 600;
  color: #3b82f6;
  font-size: 0.875rem;
  text-align: right;
}

.form-group {
  margin-bottom: 1.25rem;
}

.form-group label {
  display: block;
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 0.5rem;
  font-size: 0.95rem;
}

.required {
  color: #ef4444;
}

.optional {
  font-weight: 400;
  color: #94a3b8;
}

.form-input,
.form-textarea {
  width: 100%;
  padding: 0.75rem;
  border: 2px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.95rem;
  font-family: inherit;
}

.form-input:focus,
.form-textarea:focus {
  outline: none;
  border-color: #3b82f6;
}

.form-textarea {
  resize: vertical;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
}

.btn-primary {
  background: #3b82f6;
  color: white;
  padding: 0.75rem 1.5rem;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-primary:hover:not(:disabled) {
  background: #2563eb;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-secondary {
  background: #f1f5f9;
  color: #475569;
  padding: 0.75rem 1.5rem;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-secondary:hover {
  background: #e2e8f0;
}

/* Modal transitions */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
</style>
