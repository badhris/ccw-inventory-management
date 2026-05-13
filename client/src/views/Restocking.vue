<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <!-- Budget Input Card -->
    <div class="card budget-card">
      <div class="budget-input-section">
        <label class="budget-label">{{ t('restocking.budgetLabel') }}</label>
        <div class="budget-input-group">
          <div class="input-wrapper">
            <span class="currency-symbol">{{ currencySymbol }}</span>
            <input
              v-model.number="budget"
              type="number"
              :placeholder="t('restocking.budgetPlaceholder')"
              class="budget-input"
              min="0"
              step="1000"
            />
          </div>
          <button
            @click="analyzeRestocking"
            :disabled="loading || !budget || budget <= 0"
            class="btn-primary analyze-btn"
          >
            <span v-if="loading">{{ t('common.loading') }}</span>
            <span v-else>{{ t('restocking.analyzeButton') }}</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="loading-state">
      <div class="loading-spinner"></div>
      <p>{{ t('common.loading') }}</p>
    </div>

    <!-- Error State -->
    <div v-else-if="error" class="error-state">
      <p>{{ error }}</p>
      <button @click="analyzeRestocking" class="btn-secondary">{{ t('common.retry') }}</button>
    </div>

    <!-- Results -->
    <div v-else-if="analysis">
      <!-- Budget Summary Cards -->
      <div class="budget-summary-grid">
        <div class="stat-card primary">
          <div class="stat-label">{{ t('restocking.totalBudget') }}</div>
          <div class="stat-value">{{ formatCurrency(analysis.budget_summary.total_budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.allocated') }}</div>
          <div class="stat-value">{{ formatCurrency(analysis.total_estimated_cost) }}</div>
          <div class="stat-progress">
            <div class="progress-bar" :style="{ width: Math.min(analysis.budget_summary.utilization_percentage, 100) + '%' }"></div>
          </div>
          <div class="stat-sublabel">{{ analysis.budget_summary.utilization_percentage }}% {{ t('restocking.utilized') }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.itemsRecommended') }}</div>
          <div class="stat-value">{{ analysis.items_recommended }}</div>
          <div class="stat-sublabel">{{ t('restocking.from') }} {{ analysis.items_analyzed }} {{ t('restocking.analyzed') }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.budgetRemaining') }}</div>
          <div class="stat-value">{{ formatCurrency(analysis.budget_remaining) }}</div>
        </div>
      </div>

      <!-- Coverage Metrics -->
      <div class="card metrics-card">
        <h3 class="card-title">{{ t('restocking.coverageMetrics') }}</h3>
        <div class="metrics-grid">
          <div class="metric-item">
            <div class="metric-icon critical">🔴</div>
            <div class="metric-content">
              <div class="metric-label">{{ t('restocking.criticalItemsFixed') }}</div>
              <div class="metric-value">
                {{ analysis.coverage_metrics.items_below_reorder.before - analysis.coverage_metrics.items_below_reorder.after }}
                <span class="metric-change">
                  ({{ analysis.coverage_metrics.items_below_reorder.before }} → {{ analysis.coverage_metrics.items_below_reorder.after }})
                </span>
              </div>
            </div>
          </div>
          <div class="metric-item">
            <div class="metric-icon backlog">📦</div>
            <div class="metric-content">
              <div class="metric-label">{{ t('restocking.backlogAddressed') }}</div>
              <div class="metric-value">{{ analysis.coverage_metrics.backlog_items_addressed }}</div>
            </div>
          </div>
          <div class="metric-item">
            <div class="metric-icon demand">📈</div>
            <div class="metric-content">
              <div class="metric-label">{{ t('restocking.demandCovered') }}</div>
              <div class="metric-value">{{ analysis.coverage_metrics.forecasted_demand_covered.percentage }}%</div>
              <span class="metric-sublabel">({{ analysis.coverage_metrics.forecasted_demand_covered.items }} {{ t('restocking.items') }})</span>
            </div>
          </div>
          <div class="metric-item">
            <div class="metric-icon prevent">✅</div>
            <div class="metric-content">
              <div class="metric-label">{{ t('restocking.stockoutsPrevented') }}</div>
              <div class="metric-value">{{ analysis.coverage_metrics.estimated_stockout_prevention }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Recommendations Table -->
      <div class="card recommendations-card">
        <div class="card-header">
          <h3 class="card-title">
            {{ t('restocking.recommendations') }}
            <span v-if="selectedRecommendations.length > 0" class="selection-count">
              ({{ selectedRecommendations.length }} {{ t('restocking.selected') }})
            </span>
          </h3>
          <div class="header-actions">
            <button
              @click="selectAllRecommendations"
              class="btn-secondary"
            >
              {{ allSelected ? t('restocking.deselectAll') : t('restocking.selectAll') }}
            </button>
            <button
              @click="showApprovalModal = true"
              :disabled="selectedRecommendations.length === 0"
              class="btn-primary"
            >
              {{ t('restocking.createOrders') }} ({{ selectedRecommendations.length }})
            </button>
          </div>
        </div>

        <div class="table-container">
          <table class="recommendations-table">
            <thead>
              <tr>
                <th class="checkbox-col">
                  <input
                    type="checkbox"
                    :checked="allSelected"
                    @change="toggleSelectAll"
                  />
                </th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.tier') }}</th>
                <th class="number-col">{{ t('restocking.table.currentStock') }}</th>
                <th class="number-col">{{ t('restocking.table.suggestedQty') }}</th>
                <th class="number-col">{{ t('restocking.table.unitCost') }}</th>
                <th class="number-col">{{ t('restocking.table.totalCost') }}</th>
                <th class="number-col">{{ t('restocking.table.priority') }}</th>
                <th>{{ t('restocking.table.reasoning') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="rec in analysis.recommendations"
                :key="rec.item_id"
                :class="{ selected: isSelected(rec.item_id) }"
                @click="toggleSelection(rec.item_id)"
              >
                <td class="checkbox-col" @click.stop>
                  <input
                    type="checkbox"
                    :checked="isSelected(rec.item_id)"
                    @change="toggleSelection(rec.item_id)"
                  />
                </td>
                <td><strong>{{ rec.sku }}</strong></td>
                <td>{{ rec.item_name }}</td>
                <td>
                  <span :class="['badge', getTierClass(rec.priority_tier)]">
                    {{ t(`restocking.tiers.${rec.priority_tier}`) }}
                  </span>
                </td>
                <td class="number-col">{{ rec.current_stock }}</td>
                <td class="number-col"><strong>{{ rec.suggested_quantity }}</strong></td>
                <td class="number-col">{{ currencySymbol }}{{ rec.unit_cost.toFixed(2) }}</td>
                <td class="number-col"><strong>{{ currencySymbol }}{{ rec.total_cost.toLocaleString() }}</strong></td>
                <td class="number-col">
                  <div class="priority-score">
                    {{ rec.priority_score.toFixed(1) }}
                  </div>
                </td>
                <td>
                  <ul class="reasoning-list">
                    <li v-for="(reason, idx) in rec.reasoning" :key="idx">
                      {{ reason }}
                    </li>
                  </ul>
                </td>
              </tr>
              <tr v-if="analysis.recommendations.length === 0">
                <td colspan="10" class="empty-state">
                  {{ t('restocking.noRecommendations') }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Approval Modal -->
    <RestockingApprovalModal
      :is-open="showApprovalModal"
      :recommendations="getSelectedRecommendations()"
      :total-cost="selectedTotalCost"
      @close="showApprovalModal = false"
      @approve="handleApproval"
    />
  </div>
</template>

<script>
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import RestockingApprovalModal from '../components/RestockingApprovalModal.vue'

export default {
  name: 'Restocking',
  components: {
    RestockingApprovalModal
  },
  setup() {
    const { t, currentCurrency } = useI18n()
    const { selectedLocation, selectedCategory, getCurrentFilters } = useFilters()

    const budget = ref(50000)
    const loading = ref(false)
    const error = ref(null)
    const analysis = ref(null)
    const selectedRecommendations = ref([])
    const showApprovalModal = ref(false)

    const currencySymbol = computed(() => {
      return currentCurrency.value === 'JPY' ? '¥' : '$'
    })

    const allSelected = computed(() => {
      return analysis.value &&
             analysis.value.recommendations.length > 0 &&
             selectedRecommendations.value.length === analysis.value.recommendations.length
    })

    const selectedTotalCost = computed(() => {
      if (!analysis.value) return 0
      return selectedRecommendations.value.reduce((sum, id) => {
        const rec = analysis.value.recommendations.find(r => r.item_id === id)
        return sum + (rec?.total_cost || 0)
      }, 0)
    })

    const analyzeRestocking = async () => {
      try {
        loading.value = true
        error.value = null
        const filters = getCurrentFilters()

        analysis.value = await api.analyzeRestocking({
          budget: budget.value,
          warehouse: filters.warehouse !== 'all' ? filters.warehouse : undefined,
          category: filters.category !== 'all' ? filters.category : undefined,
          max_items: 50
        })

        // Auto-select critical items
        selectedRecommendations.value = analysis.value.recommendations
          .filter(r => r.priority_tier === 'critical')
          .map(r => r.item_id)

      } catch (err) {
        error.value = 'Failed to analyze restocking: ' + (err.response?.data?.detail || err.message)
      } finally {
        loading.value = false
      }
    }

    const isSelected = (itemId) => {
      return selectedRecommendations.value.includes(itemId)
    }

    const toggleSelection = (itemId) => {
      const index = selectedRecommendations.value.indexOf(itemId)
      if (index > -1) {
        selectedRecommendations.value.splice(index, 1)
      } else {
        selectedRecommendations.value.push(itemId)
      }
    }

    const toggleSelectAll = () => {
      if (allSelected.value) {
        selectedRecommendations.value = []
      } else {
        selectedRecommendations.value = analysis.value.recommendations.map(r => r.item_id)
      }
    }

    const selectAllRecommendations = () => {
      if (allSelected.value) {
        selectedRecommendations.value = []
      } else {
        selectedRecommendations.value = analysis.value.recommendations.map(r => r.item_id)
      }
    }

    const getSelectedRecommendations = () => {
      if (!analysis.value) return []
      return analysis.value.recommendations.filter(r =>
        selectedRecommendations.value.includes(r.item_id)
      )
    }

    const getTierClass = (tier) => {
      const classes = {
        'critical': 'danger',
        'high_demand': 'warning',
        'backlog': 'info',
        'preventive': 'success'
      }
      return classes[tier] || ''
    }

    const handleApproval = async (approvalData) => {
      try {
        loading.value = true
        const result = await api.createBulkPurchaseOrders({
          recommendations: selectedRecommendations.value,
          expected_delivery_date: approvalData.deliveryDate,
          notes: approvalData.notes
        })

        // Show success message
        alert(`Successfully created ${result.created_count} purchase orders!`)

        // Refresh analysis
        selectedRecommendations.value = []
        showApprovalModal.value = false
        await analyzeRestocking()

      } catch (err) {
        error.value = 'Failed to create purchase orders: ' + (err.response?.data?.detail || err.message)
      } finally {
        loading.value = false
      }
    }

    const formatCurrency = (amount) => {
      if (currentCurrency.value === 'JPY') {
        return `¥${(amount * 150).toLocaleString('ja-JP')}`
      }
      return `$${amount.toLocaleString('en-US', { maximumFractionDigits: 0 })}`
    }

    // Watch for filter changes
    watch([selectedLocation, selectedCategory], () => {
      if (analysis.value) {
        analyzeRestocking()
      }
    })

    return {
      t,
      budget,
      loading,
      error,
      analysis,
      selectedRecommendations,
      showApprovalModal,
      currencySymbol,
      allSelected,
      selectedTotalCost,
      analyzeRestocking,
      isSelected,
      toggleSelection,
      toggleSelectAll,
      selectAllRecommendations,
      getSelectedRecommendations,
      getTierClass,
      handleApproval,
      formatCurrency
    }
  }
}
</script>

<style scoped>
.restocking {
  padding: 2rem;
}

.page-header {
  margin-bottom: 2rem;
}

.page-header h2 {
  font-size: 2rem;
  color: #0f172a;
  margin-bottom: 0.5rem;
}

.page-header p {
  color: #64748b;
  font-size: 1rem;
}

.card {
  background: white;
  border-radius: 12px;
  padding: 1.5rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  margin-bottom: 1.5rem;
}

.budget-card {
  margin-bottom: 2rem;
}

.budget-input-section {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.budget-label {
  font-weight: 600;
  color: #1e293b;
  font-size: 0.95rem;
}

.budget-input-group {
  display: flex;
  gap: 1rem;
  align-items: center;
}

.input-wrapper {
  position: relative;
  flex: 1;
  max-width: 300px;
}

.currency-symbol {
  position: absolute;
  left: 1rem;
  top: 50%;
  transform: translateY(-50%);
  color: #64748b;
  font-weight: 500;
}

.budget-input {
  width: 100%;
  padding: 0.75rem 1rem 0.75rem 2.5rem;
  border: 2px solid #e2e8f0;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 500;
}

.budget-input:focus {
  outline: none;
  border-color: #3b82f6;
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

.loading-state,
.error-state {
  text-align: center;
  padding: 3rem;
  color: #64748b;
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #e2e8f0;
  border-top-color: #3b82f6;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin: 0 auto 1rem;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.budget-summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.stat-card {
  background: white;
  border: 2px solid #e2e8f0;
  border-radius: 12px;
  padding: 1.5rem;
}

.stat-card.primary {
  border-color: #3b82f6;
  background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%);
}

.stat-card.success {
  border-color: #10b981;
  background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
}

.stat-card.info {
  border-color: #6366f1;
  background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
}

.stat-label {
  font-size: 0.85rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.5rem;
}

.stat-value {
  font-size: 2rem;
  font-weight: 700;
  color: #0f172a;
}

.stat-sublabel {
  font-size: 0.8rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.stat-progress {
  margin-top: 0.75rem;
  height: 8px;
  background: #e2e8f0;
  border-radius: 4px;
  overflow: hidden;
}

.progress-bar {
  height: 100%;
  background: #10b981;
  transition: width 0.3s ease;
}

.metrics-card {
  margin-bottom: 1.5rem;
}

.card-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 1rem;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1.5rem;
}

.metric-item {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.metric-icon {
  font-size: 2rem;
  flex-shrink: 0;
}

.metric-content {
  flex: 1;
}

.metric-label {
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.25rem;
}

.metric-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.metric-change,
.metric-sublabel {
  font-size: 0.75rem;
  color: #94a3b8;
  margin-left: 0.5rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.header-actions {
  display: flex;
  gap: 0.75rem;
}

.selection-count {
  color: #3b82f6;
  font-size: 0.9rem;
  font-weight: 500;
}

.table-container {
  overflow-x: auto;
}

.recommendations-table {
  width: 100%;
  border-collapse: collapse;
}

.recommendations-table th {
  background: #f8fafc;
  padding: 0.75rem;
  text-align: left;
  font-weight: 600;
  color: #475569;
  font-size: 0.875rem;
  border-bottom: 2px solid #e2e8f0;
}

.recommendations-table td {
  padding: 1rem 0.75rem;
  border-bottom: 1px solid #e2e8f0;
}

.recommendations-table tbody tr {
  cursor: pointer;
  transition: background 0.2s;
}

.recommendations-table tbody tr:hover {
  background: #f8fafc;
}

.recommendations-table tbody tr.selected {
  background: #eff6ff;
}

.checkbox-col {
  width: 40px;
}

.number-col {
  text-align: right;
}

.badge {
  display: inline-block;
  padding: 0.25rem 0.75rem;
  border-radius: 12px;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
}

.badge.danger {
  background: #fee2e2;
  color: #991b1b;
}

.badge.warning {
  background: #fef3c7;
  color: #92400e;
}

.badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.badge.success {
  background: #d1fae5;
  color: #065f46;
}

.priority-score {
  font-weight: 600;
  color: #3b82f6;
}

.reasoning-list {
  list-style: disc;
  padding-left: 1.5rem;
  margin: 0;
}

.reasoning-list li {
  font-size: 0.85rem;
  color: #64748b;
  padding: 0.125rem 0;
}

.empty-state {
  text-align: center;
  padding: 3rem !important;
  color: #94a3b8;
}
</style>
