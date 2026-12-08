import { defineConfig, globalIgnores } from 'eslint/config';
import next from 'eslint-config-next/core-web-vitals';

// out/ ve .next/ eslint-config-next tarafından hariç tutulur; Playwright derlemesi (out-e2e) de üretilmiş koddur.
export default defineConfig(next, globalIgnores(['out-e2e/**']));
