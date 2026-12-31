<script lang="ts">
  interface Props {
    size?: number;
  }
  let { size = 28 }: Props = $props();
</script>

<svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" class="shrink-0">
  <rect width="32" height="32" rx="8.5" fill="#15213b" />
  <rect x="0.5" y="0.5" width="31" height="31" rx="8" fill="none" stroke="#ffffff" stroke-opacity="0.08" />
  <g stroke="#c9d4ea" stroke-opacity="0.32" stroke-width="1.1" stroke-linecap="round">
    <path d="M7 11h18M7 15h18M7 19h18M7 23h18" />
  </g>
  <path d="M19.2 9v11.6" stroke="#f0c35c" stroke-width="1.6" stroke-linecap="round" />
  <ellipse cx="16.6" cy="21" rx="3.1" ry="2.3" transform="rotate(-20 16.6 21)" fill="#f0c35c" />
</svg>
