<template>
  <div class="tech-table" :class="{ 'is-dense': dense }">
    <div class="tech-table__scroll">
      <table>
        <colgroup>
          <col v-for="col in columns" :key="`c-${col.key}`" :style="{ width: col.width || 'auto' }" />
        </colgroup>
        <thead>
          <tr>
            <th
              v-for="col in columns"
              :key="col.key"
              :style="{ textAlign: col.align || 'left' }"
            >
              {{ col.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td :colspan="columns.length" class="tech-table__state">
              <span class="tech-table__spinner" aria-hidden="true"></span>
              数据加载中…
            </td>
          </tr>
          <tr v-else-if="!rows.length">
            <td :colspan="columns.length" class="tech-table__state">{{ emptyText }}</td>
          </tr>
          <template v-else>
            <tr v-for="(row, index) in rows" :key="row[rowKey] ?? index">
              <td
                v-for="col in columns"
                :key="col.key"
                :style="{ textAlign: col.align || 'left' }"
                :class="col.className"
              >
                <slot :name="`cell-${col.key}`" :row="row" :value="row[col.key]" :index="index">
                  {{ formatCell(col, row) }}
                </slot>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
/**
 * TechTable —— 通用数据表格
 * 列定义由外部传入，单元格支持具名插槽覆盖（slot: cell-<key>），
 * 这样风险等级、操作按钮这类个性化渲染不会污染表格本身。
 */
const props = defineProps({
  columns: { type: Array, required: true },
  rows: { type: Array, default: () => [] },
  rowKey: { type: String, default: 'id' },
  loading: { type: Boolean, default: false },
  emptyText: { type: String, default: '暂无数据' },
  dense: { type: Boolean, default: false }
})

function formatCell(col, row) {
  const value = row[col.key]
  if (typeof col.formatter === 'function') return col.formatter(value, row)
  if (value === null || value === undefined || value === '') return '—'
  return value
}
</script>

<style scoped>
.tech-table {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.tech-table__scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--fs-sm);
}

thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 8px 10px;
  font-weight: 500;
  font-size: var(--fs-xs);
  letter-spacing: 0.5px;
  color: var(--c-cyan);
  text-align: left;
  white-space: nowrap;
  background: linear-gradient(180deg, #1b2b4f, #16223f);
  border-bottom: 1px solid var(--line-cyan);
}

tbody td {
  padding: 7px 10px;
  color: var(--t-1);
  border-bottom: 1px solid rgba(36, 54, 94, 0.5);
  white-space: nowrap;
}

tbody tr {
  transition: background 0.2s ease;
}

tbody tr:hover td {
  background: rgba(0, 191, 255, 0.07);
}

.is-dense tbody td {
  padding: 4px 8px;
}

.tech-table__state {
  padding: 28px 0;
  text-align: center;
  color: var(--t-3);
  font-size: var(--fs-sm);
}

.tech-table__spinner {
  display: inline-block;
  width: 12px;
  height: 12px;
  margin-right: 8px;
  vertical-align: -1px;
  border: 2px solid rgba(0, 191, 255, 0.25);
  border-top-color: var(--c-cyan);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
</style>
