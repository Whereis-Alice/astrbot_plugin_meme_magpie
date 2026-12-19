export const TEMPLATE = `
<div class="crt-chassis" aria-hidden="true">
    <div class="crt-bezel crt-bezel-l">
        <div class="crt-thumbwheel"></div>
        <div class="crt-screw"></div>
        <div class="crt-screw"></div>
    </div>
    <div class="crt-bezel crt-bezel-r">
        <div class="crt-radio-knob"></div>
        <div class="crt-screw"></div>
        <div class="crt-screw"></div>
    </div>
    <div class="crt-bezel crt-bezel-b"></div>
</div>

<datalist id="magpie-work-list">
    <option v-for="item in works" :key="item.key" :value="item.key"></option>
</datalist>
<datalist id="magpie-character-list">
    <option v-for="item in characters" :key="item.key" :value="item.key"></option>
</datalist>
<header class="codex-header">
    <div class="crt-boot" aria-hidden="true">
        <span>THIEF-OS UNIFIED OPERATING SYSTEM</span>
        <span>STASH TERMINAL READY // STOLEN GOODS ARCHIVE</span>
    </div>
    <div class="header-title">
        <button class="mobile-menu-button" type="button" @click="sidebarOpen = true"
            :aria-label="t('pages.dashboard.actions.open_navigation', 'Open navigation')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
            </svg>
        </button>
        <div class="header-icon">
            <svg style="width:28px;height:28px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                    d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
            </svg>
        </div>
        <div class="crt-mascot crt-mascot-header" role="img" aria-label="Meme Thief"></div>
        <div class="header-text">
            <h1>{{ t('pages.dashboard.header.brand', 'The Stash') }}</h1>
            <p>{{ t('pages.dashboard.header.subtitle', 'Sticker Manager') }}</p>
        </div>
        <div class="crt-title" aria-hidden="true">
            <span class="crt-title-os">THIEF-OS 3000 MK IV</span>
            <span class="crt-title-sub">STASH VAULT  //  STICKER ARCHIVE</span>
        </div>
    </div>

    <div class="stats-bar">
        <div class="stat-item">
            <span class="stat-value">{{ stats.total || 0 }}</span>
            <span class="stat-label">{{ t('pages.dashboard.stats.total', 'Total') }}</span>
        </div>
        <div class="stat-item">
            <span class="stat-value">{{ stats.categories || 0 }}</span>
            <span class="stat-label">{{ t('pages.dashboard.stats.categories', 'Categories') }}</span>
        </div>
        <div class="stat-item">
            <span class="stat-value">{{ stats.today || 0 }}</span>
            <span class="stat-label">{{ t('pages.dashboard.stats.today', 'Today') }}</span>
        </div>
    </div>

    <div class="header-right">
        <button type="button" class="codex-btn vision-settings-button" @click="openVisionProviders"
            :aria-label="t('pages.dashboard.vision.title', 'Vision models')" :title="t('pages.dashboard.vision.title', 'Vision models')">
            <svg class="vision-settings-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 4h16v16H4zM4 16l5-5 4 4 3-3 4 4M16 8h.01" />
            </svg>
            <span class="vision-settings-label">{{ t('pages.dashboard.vision.title', 'Vision models') }}</span>
        </button>
        <div class="health-indicator" :class="healthStatus">
            <span class="health-dot"></span>
            <span class="health-text">{{ getHealthText(healthStatus) }}</span>
        </div>
        <div class="theme-picker">
            <button type="button" class="theme-menu-btn"
                @click.stop="themePickerOpen = !themePickerOpen"
                :aria-expanded="themePickerOpen"
                :aria-label="t('pages.dashboard.themes.title', 'Theme')"
                :title="t('pages.dashboard.themes.title', 'Theme')">
                <svg fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                        d="M7 21a4.000 4.000 0 01-4-4V5a2 2 0 012-2h4a2 2 0 012 2v12a4.000 4.000 0 01-4 4zm0 0h12a2 2 0 002-2v-4a2 2 0 00-2-2h-2.343M11 7.343l1.657-1.657a2 2 0 012.828 0l2.829 2.829a2 2 0 010 2.828l-8.486 8.485M7 17h.01" />
                </svg>
            </button>
            <div v-if="themePickerOpen" class="theme-popover" @click.stop @keydown.esc.stop="themePickerOpen = false">
                <p class="theme-save-hint">{{ t('pages.dashboard.themes.save_hint', 'Your pick is saved as the default theme.') }}</p>
                <template v-for="group in themeOptionGroups" :key="group.key">
                    <div class="theme-group-label">{{ t('pages.dashboard.themes.group_' + group.key, group.fallback) }}</div>
                    <button v-for="opt in group.options" :key="opt.value" type="button" class="theme-option"
                        :class="{ active: themeMode === opt.value }" :aria-pressed="themeMode === opt.value"
                        @click="setThemeMode(opt.value); themePickerOpen = false">
                        <span v-if="opt.swatch" class="theme-swatch"
                            :style="{ background: 'linear-gradient(135deg, ' + opt.swatch.split(',')[0] + ' 50%, ' + opt.swatch.split(',')[1] + ' 50%)' }"></span>
                        <span v-else class="theme-swatch" style="background: conic-gradient(#161b2a 50%, #faf8f3 50%)"></span>
                        {{ t('pages.dashboard.themes.' + opt.key, opt.fallback) }}
                        <span v-if="themeMode === opt.value" class="theme-default-tag">{{ t('pages.dashboard.themes.saved_default', 'Default') }}</span>
                    </button>
                </template>
                <label v-if="effectiveTheme === 'terminal'" class="crt-color-picker">
                    {{ t('pages.dashboard.crt.title', 'CRT color') }}
                    <select :value="crtColor" @change="setCrtColor($event.target.value)">
                        <option v-for="color in crtColors" :key="color" :value="color">
                            {{ t('pages.dashboard.crt.' + color, color) }}
                        </option>
                    </select>
                </label>
            </div>
        </div>
    </div>
    <nav class="crt-pip-tabs" aria-label="Terminal sections">
        <span class="crt-pip-tab is-chrome">STAT</span>
        <button type="button" class="crt-pip-tab" :class="{ active: activeSection === 'library' }" @click="switchSection('library')">INV</button>
        <button type="button" class="crt-pip-tab" :class="{ active: activeSection === 'pending' }" @click="switchSection('pending')">DATA</button>
        <span class="crt-pip-tab is-chrome">TAGS</span>
        <span class="crt-pip-tab is-chrome">LOOT</span>
    </nav>
</header>

<div class="main-container">
    <div v-if="sidebarOpen" class="mobile-sidebar-backdrop" @click="sidebarOpen = false"></div>
    <aside class="sidebar" :class="{ 'is-open': sidebarOpen }">
        <div class="section-switcher">
            <div class="section-tab" :class="{ active: activeSection === 'pending' }" @click="switchSection('pending')">
                <svg class="section-tab-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                        d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                </svg>
                <span class="section-tab-label">{{ t('pages.dashboard.sections.pending', 'Pending') }}</span>
                <span v-if="pendingStats.pending > 0" class="section-badge">{{ pendingStats.pending }}</span>
            </div>
            <div class="section-tab" :class="{ active: activeSection === 'library' }" @click="switchSection('library')">
                <svg class="section-tab-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                        d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                </svg>
                <span class="section-tab-label">{{ t('pages.dashboard.sections.library', 'Library') }}</span>
            </div>
        </div>

        <template v-if="activeSection === 'library'">
            <div class="sidebar-divider"></div>
            <div class="sidebar-title">{{ t('pages.dashboard.categories.title', 'Categories') }}</div>
            <div class="category-list">
                <div class="category-item favorite-category" :class="{ active: selectedCategory === '__favorite__' }"
                    @click="selectLibraryCategory('__favorite__')">
                    <span class="category-icon">⭐</span>
                    <span class="category-name">{{ t('pages.dashboard.categories.favorites', 'Favorites') }}</span>
                    <span class="category-count">{{ favoriteCount }}</span>
                </div>
                <div class="category-item" :class="{ active: selectedCategory === '' }"
                    @click="selectLibraryCategory('')">
                    <span class="category-name">{{ t('pages.dashboard.categories.all', 'All') }}</span>
                    <span class="category-count">{{ stats.total || 0 }}</span>
                </div>
                <div v-for="cat in categories" :key="cat.key" class="category-item"
                    :class="{ active: selectedCategory === cat.key }" :style="catAccent(cat.key)"
                    @click="selectLibraryCategory(cat.key)">
                    <span class="cat-dot"></span>
                    <span class="category-name">{{ cat.name }}</span>
                    <span class="category-count">{{ cat.count }}</span>
                </div>
            </div>
        </template>

        <template v-if="activeSection === 'pending'">
            <div class="sidebar-divider"></div>
            <div class="pending-sidebar-stats">
                <div class="capacity-header">
                    <span class="capacity-label">{{ t('pages.dashboard.pending.pool', 'Pending Pool') }}</span>
                    <span class="capacity-count">{{ pendingStats.pending }}</span>
                </div>
                <div class="pending-capacity-bar">
                    <div class="capacity-fill"
                        :style="{ width: Math.min(100, pendingStats.pending / pendingStats.capacity * 100) + '%' }"
                        :class="{ full: pendingStats.paused }"></div>
                </div>
                <div class="capacity-sub">
                    <span>{{ t('pages.dashboard.pending.capacity', 'Capacity') }} {{ pendingStats.capacity }}</span>
                    <span v-if="pendingStats.paused" class="capacity-paused">{{ t('pages.dashboard.pending.paused', 'Paused') }}</span>
                </div>
            </div>
            <div class="sidebar-title">{{ t('pages.dashboard.pending.category_filter', 'Category Filter') }}</div>
            <div class="category-list">
                <div class="category-item" :class="{ active: pendingCategory === '' }"
                    @click="selectPendingCategory('')">
                    <span class="category-name">{{ t('pages.dashboard.categories.all', 'All') }}</span>
                    <span class="category-count">{{ pendingCategoryTotal }}</span>
                </div>
                <div v-for="cat in pendingCategories" :key="cat.key" class="category-item"
                    :class="{ active: pendingCategory === cat.key }" :style="catAccent(cat.key)"
                    @click="selectPendingCategory(cat.key)">
                    <span class="cat-dot"></span>
                    <span class="category-name">{{ cat.name }}</span>
                    <span class="category-count">{{ cat.count }}</span>
                </div>
            </div>
        </template>
    </aside>

    <main class="inventory-panel">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <template v-if="activeSection === 'library'">
            <section v-if="pixelFeaturedItem" class="pixel-featured"
                :aria-label="t('pages.dashboard.pixel.featured', 'Featured stickers')">
                <button type="button" class="pixel-featured-art" @click="openPreview(pixelFeaturedItem)"
                    :aria-label="t('pages.dashboard.pixel.preview', 'View sticker details')">
                    <img v-if="imageDataUrls[pixelFeaturedItem.hash]" :src="imageDataUrls[pixelFeaturedItem.hash]"
                        alt="" decoding="async">
                </button>
                <div class="pixel-featured-content">
                    <h2>{{ t('pages.dashboard.pixel.featured', 'Featured stickers') }}</h2>
                    <p aria-live="polite">{{ pixelFeaturedItem.desc || pixelFeaturedItem.overlay_text || getCategoryName(pixelFeaturedItem.category) }}</p>
                    <div v-if="pixelFeaturedSlides.length > 1" class="pixel-featured-controls">
                        <button type="button" @click="stepPixelFeatured(-1)"
                            :aria-label="t('pages.dashboard.pixel.previous', 'Previous featured sticker')">‹</button>
                        <span>{{ pixelFeaturedIndex % pixelFeaturedSlides.length + 1 }} / {{ pixelFeaturedSlides.length }}</span>
                        <button type="button" @click="stepPixelFeatured(1)"
                            :aria-label="t('pages.dashboard.pixel.next', 'Next featured sticker')">›</button>
                    </div>
                </div>
            </section>
            <section v-if="effectiveTheme === 'bili'" class="bili-featured" :data-tone="biliBannerSlide.tone"
                :aria-label="t('pages.dashboard.bili.featured', 'Featured stickers')">
                <div class="bili-featured-content">
                    <h2 aria-live="polite">{{ t('pages.dashboard.bili.' + biliBannerSlide.key, biliBannerSlide.title) }}</h2>
                    <button type="button" class="bili-featured-cta" @click="openBiliBanner">
                        {{ t('pages.dashboard.bili.browse', 'Browse') }} <span aria-hidden="true">→</span>
                    </button>
                </div>
                <span class="bili-featured-art" aria-hidden="true">{{ biliBannerSlide.icon }}</span>
                <div class="bili-featured-nav">
                    <button v-for="(slide, index) in biliBannerSlides" :key="slide.key" type="button"
                        :aria-pressed="index === biliBannerIndex" :aria-label="t('pages.dashboard.bili.' + slide.key, slide.title)"
                        @click="biliBannerIndex = index"></button>
                </div>
            </section>
            <div class="inventory-toolbar">
                <div class="toolbar-search">
                    <svg style="width:16px;height:16px;position:absolute;left:12px;top:50%;transform:translateY(-50%);color:var(--text-muted)"
                        fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                    </svg>
                    <input v-model="searchQuery" @input="debouncedSearch"
                        :placeholder="t('pages.dashboard.search.library', 'Search stickers...')"
                        :aria-label="t('pages.dashboard.search.library', 'Search stickers...')">
                    <button v-if="searchQuery" type="button" class="search-clear-btn" @click="clearLibrarySearch"
                        :aria-label="t('pages.dashboard.search.clear', 'Clear search')"
                        :title="t('pages.dashboard.search.clear', 'Clear search')">×</button>
                </div>

                <div class="toolbar-actions">
                    <div class="toolbar-group mobile-category-select">
                        <select v-model="selectedCategory" @change="fetchImages(1)" class="codex-input">
                            <option value="">{{ t('pages.dashboard.categories.all', 'All') }}</option>
                            <option value="__favorite__">⭐ {{ t('pages.dashboard.categories.favorites', 'Favorites') }}</option>
                            <option v-for="cat in categories" :key="cat.key" :value="cat.key">{{ cat.name }}</option>
                        </select>
                    </div>

                    <div class="toolbar-group">
                        <select v-model="sortBy" @change="fetchImages(1)" class="codex-input toolbar-sort-select">
                            <option value="newest">{{ t('pages.dashboard.sort.newest', 'Newest') }}</option>
                            <option value="oldest">{{ t('pages.dashboard.sort.oldest', 'Oldest') }}</option>
                            <option value="most_used">{{ t('pages.dashboard.sort.most_used', 'Most Used') }}</option>
                            <option value="last_used">{{ t('pages.dashboard.sort.last_used', 'Last Used') }}</option>
                        </select>
                    </div>

                    <div class="toolbar-group">
                        <div class="view-toggle-group">
                            <button type="button" class="view-toggle-btn" :class="{ active: viewMode === 'grid' }"
                                @click="setViewMode('grid')"
                                :aria-label="t('pages.dashboard.view.grid', 'Grid view')"
                                :title="t('pages.dashboard.view.grid', 'Grid view')">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                        d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                                </svg>
                            </button>
                            <button type="button" class="view-toggle-btn" :class="{ active: viewMode === 'list' }"
                                @click="setViewMode('list')"
                                :aria-label="t('pages.dashboard.view.list', 'List view')"
                                :title="t('pages.dashboard.view.list', 'List view')">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                        d="M4 6h16M4 10h16M4 14h16M4 18h16" />
                                </svg>
                            </button>
                        </div>
                    </div>

                    <div class="toolbar-group">
                        <button @click="toggleBatchMode" class="codex-btn" :class="{ primary: isBatchMode }">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                            </svg>
                            {{ isBatchMode ? t('pages.dashboard.actions.done', 'Done') : t('pages.dashboard.actions.batch', 'Batch') }}
                        </button>

                        <button @click="openEmotionsModal" class="codex-btn">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
                            </svg>
                            {{ t('pages.dashboard.actions.categories', 'Categories') }}
                        </button>
                    </div>

                    <div class="toolbar-group">
                        <button @click="openUploadModal" class="codex-btn primary">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M12 4v16m8-8H4" />
                            </svg>
                            {{ t('pages.dashboard.actions.add', 'Add') }}
                        </button>

                        <button @click="openBatchUploadModal" class="codex-btn">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                            </svg>
                            {{ t('pages.dashboard.actions.batch_import', 'Batch Import') }}
                        </button>
                        <button @click="openBatchReanalyzeModal()" class="codex-btn">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                            </svg>
                            {{ t('pages.dashboard.actions.reanalyze', '重新识别') }}
                        </button>
                        <button @click="openMissingDescModal()" class="codex-btn"
                            :title="t('pages.dashboard.missing_desc.tip', '找出描述为空、也就是列表里显示「暂无描述」的条目，逐张补写或整批重新识别')">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M12 9v2m0 4h.01M5 19h14a2 2 0 001.84-2.75L13.74 4a2 2 0 00-3.5 0L3.2 16.25A2 2 0 005 19z" />
                            </svg>
                            {{ t('pages.dashboard.actions.missing_desc', '识别失败') }}
                            <span v-if="stats.no_desc > 0" class="md-badge">{{ stats.no_desc }}</span>
                        </button>
                        <button @click="openSourceModal" class="codex-btn"
                            :title="t('pages.dashboard.sources.tip', '从压缩包、GitHub 仓库或 HTTP 目录整份导入别人做好的表情包')">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M8 12h8m-4-4v8M5 19a4 4 0 010-8 7 7 0 0113.8 1.6A3.5 3.5 0 0118.5 19H5z" />
                            </svg>
                            {{ t('pages.dashboard.actions.sources', '外部源') }}
                        </button>
                        <button @click="openExportModal" class="codex-btn"
                            :title="t('pages.dashboard.export.tip', '把图库导出成备份包：包含描述、标签、分类、收藏等完整信息，可再导入回来')">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M12 4v12m0 0l-4-4m4 4l4-4" />
                            </svg>
                            {{ t('pages.dashboard.actions.export', '导出') }}
                        </button>
                        <button @click="runStorageCleanup" class="codex-btn">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M3 6h18M8 6V4h8v2m-6 4v7m4-7v7M6 6l1 14h10l1-14" />
                            </svg>
                            {{ t('pages.dashboard.actions.storage_cleanup', 'Storage Cleanup') }}
                        </button>
                        <button @click="clearAllImages" class="codex-btn danger" :disabled="clearingImages || stats.total <= 0"
                            :title="t('pages.dashboard.actions.clear_library_tip', '删除图库里的全部表情包（含磁盘文件），不可恢复')">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                            </svg>
                            {{ clearingImages ? t('pages.dashboard.actions.clearing', 'Clearing...') : t('pages.dashboard.actions.clear_library', '清空表情库') }}
                        </button>
                    </div>
                </div>
            </div>

            <div class="character-filter-bar">
                <span class="character-filter-label">{{ t('pages.dashboard.characters.title', '角色') }}</span>
                <button type="button" class="character-chip" :class="{ active: !selectedCharacter }"
                    @click="selectLibraryCharacter('')">
                    {{ t('pages.dashboard.characters.all', '全部角色') }}
                </button>
                <button type="button" class="character-chip" :class="{ active: selectedCharacter === '__none__' }"
                    @click="selectLibraryCharacter('__none__')">
                    {{ t('pages.dashboard.characters.unassigned', '未分配') }}
                    <span class="character-chip-count">{{ unassignedCharacterCount }}</span>
                </button>
                <button v-for="item in characters" :key="item.key" type="button" class="character-chip"
                    :class="{ active: selectedCharacter === item.key }"
                    @click="selectLibraryCharacter(item.key)">
                    {{ item.name }}
                    <span class="character-chip-count">{{ item.count || 0 }}</span>
                </button>
                <button type="button" @click="openCharactersModal" class="codex-btn character-manage-btn">
                    {{ t('pages.dashboard.actions.characters', '角色管理') }}
                </button>
            </div>

            <div v-if="loading" class="skeleton-grid">
                <div v-for="n in pageSize" :key="n" class="skeleton-card">
                    <div class="skeleton-image"></div>
                    <div class="skeleton-text"></div>
                </div>
            </div>

            <div v-else-if="images.length === 0" class="empty-state">
                <div class="crt-mascot crt-mascot-empty" role="img" aria-label="Meme Thief"></div>
                <svg class="empty-state-icon" style="width:64px;height:64px;opacity:0.3;margin-bottom:16px" fill="none" stroke="currentColor"
                    viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                        d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                </svg>
                <p style="font-family:'Cinzel',serif;font-size:1.125rem">{{ t('pages.dashboard.empty.library_title', 'No stickers yet') }}</p>
                <p style="font-size:0.875rem;margin-top:8px;color:var(--text-muted)">{{ t('pages.dashboard.empty.library_hint', 'Click "Add" to upload a new sticker.') }}</p>
            </div>

            <div v-else class="inventory-grid" :class="{ 'list-mode': viewMode === 'list' }">
                <div v-for="img in images" :key="img.file_name || img.hash" class="item-slot"
                    :class="{ selected: selectedImages.has(img.hash) }"
                    @mouseenter="onItemSlotEnter($event)"
                    @click="isBatchMode ? toggleSelection(img) : openPreview(img)">
                    <div v-if="isBatchMode" class="batch-indicator">
                        <svg v-if="selectedImages.has(img.hash)" style="width:12px;height:12px" fill="none"
                            stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7" />
                        </svg>
                    </div>

                    <button class="favorite-btn" :class="{ active: img.is_favorite }" @click.stop="toggleFavorite(img)"
                        :title="img.is_favorite ? t('pages.dashboard.actions.unfavorite', 'Remove favorite') : t('pages.dashboard.actions.favorite', 'Favorite')">
                        <svg viewBox="0 0 24 24">
                            <path
                                d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
                        </svg>
                    </button>

                    <div class="item-image" :data-hash="img.hash">
                        <div v-if="!imageDataUrls[img.hash]" class="image-placeholder"
                            :style="{ backgroundColor: hashToColor(img.hash) }"></div>
                        <img v-else :src="imageDataUrls[img.hash]" loading="lazy" decoding="async"
                            :alt="img.desc" class="fade-in">
                    </div>
                    <span v-if="img.character" class="item-character-badge">{{ characterLabel(img.character) }}</span>
                    <span v-if="(img.use_count || 0) > 1" class="item-stack-count">{{ img.use_count }}</span>

                    <div class="item-info">
                        <div class="list-main">
                            <div class="item-category">
                                <span class="cat-dot" :style="catAccent(img.category)"></span>
                                {{ getCategoryName(img.category) }}
                                <span v-if="img.character" class="item-character-tag">{{ characterLabel(img.character) }}</span>
                            </div>
                            <div v-if="viewMode === 'list'" class="list-desc">{{ img.desc || t('pages.dashboard.messages.no_description', 'No description') }}</div>
                            <div v-if="viewMode === 'list' && (img.tags || []).length" class="list-tags">
                                <span v-for="tag in img.tags.slice(0, 4)" :key="tag" class="tag list-tag">{{ tag }}</span>
                            </div>
                        </div>
                        <div v-if="viewMode === 'list'" class="list-side">
                            <span class="list-use">{{ t('pages.dashboard.fields.use_count', 'Use Count') }} {{ img.use_count || 0 }}</span>
                            <span class="list-date">{{ formatDate(img.created_at) }}</span>
                            <span class="scope-pill" :class="img.scope_mode === 'local' ? 'local' : 'public'">{{
                                getScopeLabel(img.scope_mode) }}</span>
                        </div>
                        <div v-else class="item-meta-row">
                            <span class="scope-pill" :class="img.scope_mode === 'local' ? 'local' : 'public'">{{
                                getScopeLabel(img.scope_mode) }}</span>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 列表非空就显示翻页栏：否则把每页条数调大后，档位选择器会跟着翻页栏一起消失 -->
            <div v-if="total > 0" class="pagination-bar">
                <button @click="prevPage" :disabled="currentPage === 1" class="codex-btn"
                    :class="{ disabled: currentPage === 1 }">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
                    </svg>
                    {{ t('pages.dashboard.pagination.prev', 'Previous') }}
                </button>

                <span class="page-info">{{ currentPage }} / {{ Math.ceil(total / pageSize) }}</span>

                <button @click="nextPage" :disabled="currentPage * pageSize >= total" class="codex-btn"
                    :class="{ disabled: currentPage * pageSize >= total }">
                    {{ t('pages.dashboard.pagination.next', 'Next') }}
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                    </svg>
                </button>

                <label class="page-size-label">
                    {{ t('pages.dashboard.pagination.per_page', 'Per page') }}
                    <select class="page-size-select" :value="pageSizeMode"
                        @change="setPageSizeMode($event.target.value)">
                        <option value="auto">{{ t('pages.dashboard.pagination.auto', 'Auto') }}</option>
                        <option value="60">60</option>
                        <option value="120">120</option>
                        <option value="240">240</option>
                    </select>
                </label>
            </div>
        </template>

        <template v-if="activeSection === 'pending'">
            <div class="pending-progress">
                <div class="progress-track">
                    <div class="progress-fill"
                        :style="{ width: Math.min(100, pendingStats.pending / pendingStats.capacity * 100) + '%' }"
                        :class="{ full: pendingStats.paused }"></div>
                </div>
                <div class="progress-info">
                    <span>{{ t('pages.dashboard.pending.progress', 'Pending') }} {{ pendingStats.pending }} / {{ pendingStats.capacity }}</span>
                    <span v-if="pendingStats.paused" class="progress-paused-label">{{ t('pages.dashboard.pending.paused_hint', 'Stealing is paused and will resume after review.') }}</span>
                </div>
            </div>

            <div class="inventory-toolbar">
                <div class="toolbar-search">
                    <svg style="width:16px;height:16px;position:absolute;left:12px;top:50%;transform:translateY(-50%);color:var(--text-muted)"
                        fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                    </svg>
                    <input v-model="pendingSearchQuery" @input="pendingDebouncedSearch"
                        :placeholder="t('pages.dashboard.search.pending', 'Search pending stickers...')"
                        :aria-label="t('pages.dashboard.search.pending', 'Search pending stickers...')">
                    <button v-if="pendingSearchQuery" type="button" class="search-clear-btn" @click="clearPendingSearch"
                        :aria-label="t('pages.dashboard.search.clear', 'Clear search')"
                        :title="t('pages.dashboard.search.clear', 'Clear search')">×</button>
                </div>

                <div class="toolbar-actions">
                    <div class="toolbar-group">
                        <button @click="openBatchReanalyzeModal(null, 'pending')" class="codex-btn"
                            :title="t('pages.dashboard.reanalyze.pending_tip', '对待审核的图片批量重跑视觉识别，通过前先把标注补齐')">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                            </svg>
                            {{ t('pages.dashboard.actions.reanalyze', '重新识别') }}
                        </button>
                        <button @click="togglePendingBatchMode" class="codex-btn"
                            :class="{ primary: pendingBatchMode }">
                            <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                            </svg>
                            {{ pendingBatchMode ? t('pages.dashboard.actions.done', 'Done') : t('pages.dashboard.actions.batch', 'Batch') }}
                        </button>
                    </div>

                    <div v-if="pendingBatchMode" class="toolbar-group pending-batch-actions">
                        <button @click="toggleSelectAllPending" class="codex-btn select-all-btn"
                            :disabled="pendingImages.length === 0">
                            {{ allPendingSelected ? '☐ ' + t('pages.dashboard.actions.deselect_page', 'Deselect page') : '☑ ' + t('pages.dashboard.actions.select_page', 'Select page') }}
                        </button>
                        <button v-if="pendingTotal > pendingPageSize" @click="selectAllPendingResults"
                            class="codex-btn select-all-btn" :disabled="selectingAllPending">
                            ☑ {{ t('pages.dashboard.actions.select_all_results', 'Select all {count}').replace('{count}', pendingTotal) }}
                        </button>
                        <button v-if="pendingSelectedImages.size > 0" @click="clearPendingSelection" class="codex-btn">
                            ✕ {{ t('pages.dashboard.actions.clear_selection', 'Clear selection') }}
                        </button>
                        <button @click="openBatchReanalyzeModal('selected', 'pending')" class="codex-btn">&#8635; {{ t('pages.dashboard.actions.reanalyze', '重新识别') }}</button>
                        <button @click="approvePendingBatch" class="codex-btn approve-batch-btn">✅ {{ t('pages.dashboard.actions.approve_all', 'Approve All') }}</button>
                        <button @click="rejectPendingBatch(false)" class="codex-btn reject-batch-btn">🗑 {{ t('pages.dashboard.actions.delete_all', 'Delete All') }}</button>
                        <button @click="rejectPendingBatch(true)" class="codex-btn reject-bl-batch-btn">🚫 {{ t('pages.dashboard.actions.delete_blacklist', 'Delete + Blacklist') }}</button>
                    </div>
                </div>
            </div>

            <div v-if="!pendingLoading && pendingImages.length" class="kbd-hints">
                <span><kbd>←</kbd><kbd>→</kbd>{{ t('pages.dashboard.kbd.navigate', 'Navigate') }}</span>
                <span><kbd>A</kbd>{{ t('pages.dashboard.actions.approve', 'Approve') }}</span>
                <span><kbd>R</kbd>{{ t('pages.dashboard.actions.delete', 'Delete') }}</span>
                <span><kbd>B</kbd>{{ t('pages.dashboard.actions.blacklist', 'Blacklist') }}</span>
                <span><kbd>E</kbd>{{ t('pages.dashboard.actions.edit_approve', 'Edit & approve') }}</span>
                <span><kbd>Esc</kbd>{{ t('pages.dashboard.kbd.clear_focus', 'Clear focus') }}</span>
            </div>

            <div v-if="pendingLoading" class="skeleton-grid">
                <div v-for="n in pendingPageSize" :key="n" class="skeleton-card">
                    <div class="skeleton-image"></div>
                    <div class="skeleton-text"></div>
                </div>
            </div>

            <div v-else-if="pendingImages.length === 0" class="empty-state">
                <div class="crt-mascot crt-mascot-empty" role="img" aria-label="Meme Thief"></div>
                <svg class="empty-state-icon" style="width:64px;height:64px;opacity:0.3;margin-bottom:16px" fill="none" stroke="currentColor"
                    viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M5 13l4 4L19 7" />
                </svg>
                <p style="font-family:'Cinzel',serif;font-size:1.125rem">{{ t('pages.dashboard.empty.pending_title', 'No pending stickers') }}</p>
                <p style="font-size:0.875rem;margin-top:8px;color:var(--text-muted)">{{ t('pages.dashboard.empty.pending_hint', 'Newly stolen stickers will wait here for review.') }}</p>
            </div>

            <div v-else class="pending-grid">
                <div v-for="item in pendingImages" :key="item.id" class="pending-card"
                    :class="{ selected: pendingSelectedImages.has(item.id), 'kbd-focused': focusedPendingId === item.id }"
                    :data-pending-id="item.id"
                    @click="pendingBatchMode ? togglePendingSelection(item) : null">
                    <div v-if="pendingBatchMode" class="batch-indicator">
                        <svg v-if="pendingSelectedImages.has(item.id)" style="width:12px;height:12px" fill="none"
                            stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7" />
                        </svg>
                    </div>

                    <div class="pending-image" :data-hash="item.hash">
                        <div v-if="!imageDataUrls[item.hash]" class="image-placeholder"
                            :style="{ backgroundColor: hashToColor(item.hash) }"></div>
                        <img v-else :src="imageDataUrls[item.hash]" loading="lazy" decoding="async"
                            :alt="item.desc" class="fade-in">
                    </div>

                    <div class="pending-info">
                        <div class="pending-meta">
                            <span class="pending-category-badge">{{ getCategoryName(item.category) }}</span>
                            <span v-if="item.character" class="item-character-tag">{{ characterLabel(item.character) }}</span>
                            <span v-if="item.scope_mode === 'local'" class="scope-pill local">{{ t('pages.dashboard.scope.local_short', 'Local') }}</span>
                            <span class="pending-source">{{ item.source === 'auto' ? '🤖' : '👤' }}</span>
                        </div>
                        <div class="pending-desc">{{ item.desc || t('pages.dashboard.messages.no_description', 'No description') }}</div>
                        <div class="pending-tags" v-if="(item.tags || []).length">
                            <span v-for="tag in item.tags" :key="tag" class="tag pending-tag">{{ tag }}</span>
                        </div>
                        <div class="pending-actions" v-if="!pendingBatchMode">
                            <button type="button" @click.stop="approvePending(item.id)"
                                class="pending-btn approve-btn"
                                :aria-label="t('pages.dashboard.actions.approve', 'Approve')"
                                :data-tooltip="t('pages.dashboard.actions.approve', 'Approve')">
                                <svg aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5"
                                        d="M5 13l4 4L19 7" />
                                </svg>
                            </button>
                            <button type="button" @click.stop="openPendingEdit(item)"
                                class="pending-btn edit-btn"
                                :aria-label="t('pages.dashboard.actions.edit_approve', 'Edit & approve')"
                                :data-tooltip="t('pages.dashboard.actions.edit_approve', 'Edit & approve')">
                                <svg aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                        d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                                </svg>
                            </button>
                            <button type="button" @click.stop="rejectPending(item.id)"
                                class="pending-btn reject-btn"
                                :aria-label="t('pages.dashboard.actions.delete', 'Delete')"
                                :data-tooltip="t('pages.dashboard.actions.delete', 'Delete')">
                                <svg aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                        d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                </svg>
                            </button>
                            <button type="button" @click.stop="rejectPending(item.id, true)"
                                class="pending-btn reject-bl-btn"
                                :aria-label="t('pages.dashboard.actions.blacklist', 'Blacklist')"
                                :data-tooltip="t('pages.dashboard.actions.blacklist', 'Blacklist')">
                                <svg aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                        d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
                                </svg>
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <div v-if="pendingTotal > 0" class="pagination-bar">
                <button @click="pendingCurrentPage > 1 && fetchPendingImages(pendingCurrentPage - 1)"
                    :disabled="pendingCurrentPage === 1" class="codex-btn"
                    :class="{ disabled: pendingCurrentPage === 1 }">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
                    </svg>
                    {{ t('pages.dashboard.pagination.prev', 'Previous') }}
                </button>

                <span class="page-info">{{ pendingCurrentPage }} / {{ Math.ceil(pendingTotal / pendingPageSize) }}</span>

                <button
                    @click="pendingCurrentPage * pendingPageSize < pendingTotal && fetchPendingImages(pendingCurrentPage + 1)"
                    :disabled="pendingCurrentPage * pendingPageSize >= pendingTotal" class="codex-btn"
                    :class="{ disabled: pendingCurrentPage * pendingPageSize >= pendingTotal }">
                    {{ t('pages.dashboard.pagination.next', 'Next') }}
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                    </svg>
                </button>

                <label class="page-size-label">
                    {{ t('pages.dashboard.pagination.per_page', 'Per page') }}
                    <select class="page-size-select" :value="pageSizeMode"
                        @change="setPageSizeMode($event.target.value)">
                        <option value="auto">{{ t('pages.dashboard.pagination.auto', 'Auto') }}</option>
                        <option value="60">60</option>
                        <option value="120">120</option>
                        <option value="240">240</option>
                    </select>
                </label>
            </div>
        </template>
    </main>
</div>

<div class="crt-mascot crt-mascot-mascot" role="img" aria-label="Meme Thief"></div>
<footer class="crt-hud" aria-hidden="true">
    <div class="crt-hud-group">
        <span class="crt-hud-k">HP</span>
        <div class="crt-hud-bar"><i :style="{ width: hudHpPct }"></i></div>
        <span class="crt-hud-v">{{ stats.total || 0 }}</span>
    </div>
    <div class="crt-hud-group">
        <span class="crt-hud-k">AP</span>
        <div class="crt-hud-bar"><i :style="{ width: hudApPct }"></i></div>
        <span class="crt-hud-v">{{ pendingStats.pending || 0 }}</span>
    </div>
    <div class="crt-hud-group">
        <span class="crt-hud-k">LVL</span>
        <div class="crt-hud-bar crt-hud-xp"><i :style="{ width: hudXpPct }"></i></div>
        <span class="crt-hud-v">{{ stats.today || 0 }}</span>
    </div>
</footer>

<div v-if="previewOpen" class="modal-overlay" data-modal-guard="preview"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closePreview)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ isEditing ? t('pages.dashboard.modal.edit', 'Edit') : t('pages.dashboard.modal.details', 'Details') }}</h2>
            <button @click="closePreview" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-content">
            <div v-if="!isEditing" class="item-detail">
                <div class="item-preview">
                    <button v-if="images.length > 1" @click.stop="prevImage" class="nav-btn left">
                        <svg style="width:24px;height:24px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
                        </svg>
                    </button>

                    <img :key="previewItem?.hash" class="fade-in"
                        :src="originalDataUrls[previewItem?.hash] || imageDataUrls[previewItem?.hash] || PLACEHOLDER"
                        :alt="previewItem?.desc"
                        :class="{ zoomable: previewZoom === 1, zoomed: previewZoom > 1, panning: isPanning }"
                        :style="{ transform: previewTransform }"
                        decoding="async"
                        @wheel.prevent="onPreviewWheel"
                        @mousedown.prevent="startPan"
                        @dblclick.prevent="toggleZoom">
                    <div v-if="previewLoading" class="preview-loading">{{ t('pages.dashboard.messages.loading_original', 'Loading full image…') }}</div>

                    <button v-if="images.length > 1" @click.stop="nextImage" class="nav-btn right">
                        <svg style="width:24px;height:24px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                        </svg>
                    </button>

                    <div v-if="previewZoom > 1" class="zoom-indicator">{{ Math.round(previewZoom * 100) }}%</div>
                </div>

                <div class="item-stats">
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.category', 'Category') }}</span>
                        <span class="stat-value">{{ getCategoryName(previewItem?.category) }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.scope', 'Scope') }}</span>
                        <span class="stat-value">
                            <span class="scope-pill"
                                :class="previewItem?.scope_mode === 'local' ? 'local' : 'public'">{{
                                getScopeLabel(previewItem?.scope_mode) }}</span>
                        </span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.use_count', 'Use Count') }}</span>
                        <span class="stat-value">{{ previewItem?.use_count || 0 }} {{ t('pages.dashboard.units.times', 'times') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.last_used', 'Last Used') }}</span>
                        <span class="stat-value">{{ previewItem?.last_used_at ? formatDate(previewItem.last_used_at) : t('pages.dashboard.messages.never_used', 'Never used') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.favorite', 'Favorite') }}</span>
                        <button class="favorite-toggle-btn" :class="{ active: previewItem?.is_favorite }"
                            @click="toggleFavorite(previewItem)">
                            {{ previewItem?.is_favorite ? t('pages.dashboard.messages.favorited', 'Favorited') : t('pages.dashboard.messages.not_favorited', 'Not favorited') }}
                        </button>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.origin', 'Origin') }}</span>
                        <span class="stat-value">{{ formatOriginTarget(previewItem?.origin_target) }}</span>
                    </div>
                    <div v-if="previewItem?.width || previewItem?.format || previewItem?.bytes" class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.image_meta', 'Image') }}</span>
                        <span class="stat-value">{{ [previewItem?.width && previewItem?.height ? previewItem.width + '×' + previewItem.height : '', previewItem?.format ? String(previewItem.format).toUpperCase() : '', formatBytes(previewItem?.bytes)].filter(Boolean).join(' · ') }}</span>
                    </div>
                    <div v-if="previewItem?.add_method || previewItem?.reviewed_at" class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.added', 'Added') }}</span>
                        <span class="stat-value">{{ formatAddMethod(previewItem?.add_method) }}{{ previewItem?.reviewed_at ? ' · ' + t('pages.dashboard.fields.reviewed_at', 'Reviewed') + ' ' + formatDate(previewItem.reviewed_at) : '' }}</span>
                    </div>
                    <div v-if="previewItem?.source_url" class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.source', 'Source') }}</span>
                        <span class="stat-value" style="word-break:break-all">{{ previewItem.source_url }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.description', 'Description') }}</span>
                    </div>
                    <div class="desc-quote">
                        <p style="margin:0;color:var(--text-main);font-style:italic">
                            {{ previewItem?.desc || t('pages.dashboard.messages.no_description', 'No description') }}
                        </p>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.character', '角色') }}</span>
                        <span class="stat-value">{{ characterLabel(previewItem?.character) }}{{ previewItem?.character && previewItem?.category ? ' : ' + previewItem.category : '' }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.work', '作品') }}</span>
                        <span class="stat-value">{{ previewItem?.work || t('pages.dashboard.messages.no_work', '未标注') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.overlay_text', '图上文字') }}</span>
                        <span class="stat-value">{{ previewItem?.overlay_text || t('pages.dashboard.messages.no_overlay_text', '无') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.tags', 'Tags') }}</span>
                    </div>
                    <div class="item-tags" style="margin-bottom:12px">
                        <span v-for="tag in (previewItem?.tags || [])" :key="tag" class="tag">
                            {{ tag }}
                        </span>
                        <span v-if="!(previewItem?.tags || []).length"
                            style="font-size:0.85rem;color:var(--text-muted)">{{ t('pages.dashboard.messages.no_tags', 'No tags') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.scenes', 'Scenes') }}</span>
                    </div>
                    <div class="item-tags" style="margin-bottom:12px">
                        <span v-for="scene in (previewItem?.scenes || [])" :key="scene" class="tag scene-tag">
                            {{ scene }}
                        </span>
                        <span v-if="!(previewItem?.scenes || []).length"
                            style="font-size:0.85rem;color:var(--text-muted)">{{ t('pages.dashboard.messages.no_scenes', 'No scenes') }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.created_at', 'Added At') }}</span>
                        <span class="stat-value">{{ formatDate(previewItem?.created_at) }}</span>
                    </div>
                    <div class="stat-row">
                        <span class="stat-name">{{ t('pages.dashboard.fields.id', '编号') }}</span>
                        <span class="stat-value" style="font-size:0.75rem;word-break:break-all">{{ previewItem?.hash?.slice(0, 16) }}...</span>
                    </div>
                </div>
            </div>

            <div v-else class="modal-pad" style="width:100%">
                <div style="max-width:500px;margin:0 auto">
                    <div v-if="singleReanalyze.text" class="reanalyze-note" :class="singleReanalyze.tone">
                        {{ singleReanalyze.text }}
                    </div>
                    <div style="margin-bottom:20px">
                        <label
                            class="form-label">{{ t('pages.dashboard.fields.category', 'Category') }}</label>
                        <select v-model="editForm.category" class="codex-input">
                            <option v-for="cat in categories" :key="cat.key" :value="cat.key">{{ cat.name }}</option>
                        </select>
                    </div>

                    <div style="margin-bottom:20px">
                        <label
                            class="form-label">{{ t('pages.dashboard.fields.scope', 'Scope') }}</label>
                        <select v-model="editForm.scope_mode" class="codex-input">
                            <option value="public">{{ t('pages.dashboard.scope.public', 'Public') }}</option>
                            <option value="local">{{ t('pages.dashboard.scope.local', 'Local only') }}</option>
                        </select>
                        <div class="form-hint">{{ t('pages.dashboard.fields.origin', 'Origin') }}: {{ formatOriginTarget(previewItem?.origin_target) }}</div>
                    </div>

                    <div style="margin-bottom:20px">
                        <label
                            class="form-label">{{ t('pages.dashboard.fields.description', 'Description') }}</label>
                        <textarea v-model="editForm.desc" class="codex-input" rows="3"></textarea>
                    </div>

                    <div style="margin-bottom:20px">
                        <label class="form-label">{{ t('pages.dashboard.fields.character', '角色') }}</label>
                        <select v-model="editForm.character" class="codex-input">
                            <option value="">{{ t('pages.dashboard.characters.unassigned', '未分配') }}</option>
                            <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name }}</option>
                        </select>
                    </div>

                    <div style="margin-bottom:20px">
                        <label class="form-label">{{ t('pages.dashboard.fields.work', '作品') }}</label>
                        <input v-model="editForm.work" type="text" class="codex-input" list="magpie-work-list"
                            :placeholder="t('pages.dashboard.placeholders.work', '出自哪部作品，如 孤独摇滚')">
                    </div>

                    <div style="margin-bottom:20px">
                        <label class="form-label">{{ t('pages.dashboard.fields.overlay_text', '图上文字') }}</label>
                        <input v-model="editForm.overlay_text" type="text" class="codex-input"
                            :placeholder="t('pages.dashboard.placeholders.overlay_text', '图上印的字')">
                    </div>

                    <div style="margin-bottom:20px">
                        <label
                            class="form-label">{{ t('pages.dashboard.fields.scenes', 'Scenes') }} ({{ t('pages.dashboard.messages.scene_separator_hint', 'comma separated') }})</label>
                        <input v-model="editForm.scene" type="text" class="codex-input"
                            :placeholder="t('pages.dashboard.placeholders.edit_scene', 'Example: celebration, happy')">
                    </div>

                    <div style="margin-bottom:20px">
                        <label
                            class="form-label">{{ t('pages.dashboard.fields.tags', 'Tags') }} ({{ t('pages.dashboard.messages.tag_separator_hint', 'comma separated') }})</label>
                        <input v-model="editForm.tags" type="text" class="codex-input"
                            :placeholder="t('pages.dashboard.placeholders.edit_tags', 'Example: cute, funny, rare')">
                    </div>
                </div>
            </div>
        </div>

        <div class="modal-actions">
            <template v-if="!isEditing">
                <a href="#" @click.prevent="downloadImage(previewItem)" class="codex-btn" style="flex:1">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                    </svg>
                    {{ t('pages.dashboard.actions.download', 'Download') }}
                </a>
                <button @click="startEdit" class="codex-btn" style="flex:1">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                    </svg>
                    {{ t('pages.dashboard.actions.edit', 'Edit') }}
                </button>
<button @click="reanalyzePreviewItem" class="codex-btn" style="flex:1" :disabled="analyzing"
                    :title="t('pages.dashboard.reanalyze.single_tip', '重新跑一次视觉识别；结果只填进编辑表单，点保存才会写入')">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                    </svg>
                    <span v-if="analyzing">{{ t('pages.dashboard.actions.analyzing', 'Analyzing...') }}</span>
                    <span v-else>{{ t('pages.dashboard.actions.reanalyze', '重新识别') }}</span>
                </button>
                <button @click="toggleScope(previewItem, previewItem?.scope_mode === 'local' ? 'public' : 'local')"
                    class="codex-btn" style="flex:1">
                    {{ previewItem?.scope_mode === 'local' ? t('pages.dashboard.actions.unset_local', 'Unset Local') : t('pages.dashboard.actions.set_local', 'Set Local') }}
                </button>
                <button @click="deleteImage(previewItem)" class="codex-btn danger" style="flex:1">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                    {{ t('pages.dashboard.actions.delete', 'Delete') }}
                </button>
                <button @click="deleteImage(previewItem, true)" class="codex-btn danger" style="flex:1"
                    :title="t('pages.dashboard.actions.blacklist', 'Blacklist')">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
                    </svg>
                    {{ t('pages.dashboard.actions.blacklist', 'Blacklist') }}
                </button>
            </template>
            <template v-else>
                <button @click="cancelEdit" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="reanalyzePreviewItem" class="codex-btn" style="flex:1" :disabled="analyzing"
                    :title="t('pages.dashboard.reanalyze.single_tip', '重新跑一次视觉识别；结果只填进编辑表单，点保存才会写入')">
                    <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                            d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                    </svg>
                    <span v-if="analyzing">{{ t('pages.dashboard.actions.analyzing', 'Analyzing...') }}</span>
                    <span v-else>{{ t('pages.dashboard.actions.reanalyze', '重新识别') }}</span>
                </button>
                <button @click="saveEdit" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.save', 'Save') }}</button>
            </template>
        </div>
    </div>
</div>

<div v-if="uploadOpen" class="modal-overlay" data-modal-guard="upload"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeUploadModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-md">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.add_sticker', 'Add Sticker') }}</h2>
            <button @click="closeUploadModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <form @submit.prevent="submitUpload" class="modal-pad">
            <div class="upload-area" @click="$refs.fileInput.click()">
                <input ref="fileInput" type="file" accept="image/*" @change="handleFileSelect" style="display:none">

                <div v-if="uploadPreviewUrl" class="upload-preview-row">
                    <img :src="uploadPreviewUrl" class="upload-preview">
                    <div class="upload-preview-info">
                        <p class="upload-preview-name">{{ uploadFile?.name }}</p>
                        <p class="upload-preview-size">{{ (uploadFile?.size / 1024).toFixed(1) }} KB</p>
                    </div>
                </div>

                <div v-else>
                    <svg style="width:48px;height:48px;margin:0 auto 16px auto;color:var(--gold-dim);opacity:0.5;display:block"
                        fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                            d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <p style="margin:0;color:var(--text-muted);font-family:'Cinzel',serif;text-align:center">{{ t('pages.dashboard.upload.click_to_upload', 'Click to upload an image') }}</p>
                </div>
            </div>

            <div class="mt-20">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
                    <label
                        class="form-label inline">{{ t('pages.dashboard.fields.category', 'Category') }} *</label>
                    <button v-if="uploadFile" type="button" @click.prevent="analyzeImage"
                        :disabled="analyzing || !uploadFile" class="codex-btn"
                        style="font-size:0.7rem;padding:6px 12px;min-height:auto">
                        <svg v-if="!analyzing" style="width:14px;height:14px" fill="none" stroke="currentColor"
                            viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                d="M13 10V3L4 14h7v7l9-11h-7z" />
                        </svg>
                        <svg v-else style="width:14px;height:14px;animation:spin 1s linear infinite" fill="none"
                            viewBox="0 0 24 24">
                            <circle style="opacity:0.25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                            <path style="opacity:0.75" fill="currentColor"
                                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        <span v-if="analyzing">{{ t('pages.dashboard.actions.analyzing', 'Analyzing...') }}</span>
                        <span v-else>{{ t('pages.dashboard.actions.auto_analyze', 'Auto Analyze') }}</span>
                    </button>
                </div>
                <select v-model="uploadForm.emotion" class="codex-input" required>
                    <option value="">{{ t('pages.dashboard.placeholders.select_category', 'Select a category...') }}</option>
                    <option v-for="emo in availableEmotions" :key="emo.key" :value="emo.key">{{ emo.name || emo.key }}</option>
                </select>
            </div>

            <div v-if="analysisScenes.length" class="analysis-result mt-16">
                <div class="analysis-result-head">
                    <div class="analysis-result-title">{{ t('pages.dashboard.analysis.scenes_title', 'Detected scenes') }}</div>
                    <div class="analysis-result-subtitle">{{ t('pages.dashboard.analysis.scenes_hint', 'Click a tag to add or remove it from the scene field.') }}</div>
                </div>
                <div class="item-tags" style="margin-top:10px">
                    <button v-for="scene in analysisScenes" :key="scene" type="button"
                        class="tag scene-tag scene-tag-btn" :class="{ active: isSceneSelected(scene) }"
                        @click="toggleScene(scene)">
                        {{ scene }}
                    </button>
                </div>
            </div>

            <div class="mt-16">
                <label
                    class="form-label">{{ t('pages.dashboard.fields.scenes', 'Scenes') }}</label>
                <input v-model="uploadForm.scene" type="text" class="codex-input"
                    :placeholder="t('pages.dashboard.placeholders.upload_scene', 'Example: office, chat window, late night')">
                <p class="hint-text" style="margin:8px 0 0">{{ t('pages.dashboard.messages.scene_input_hint', 'You can separate scenes with commas or semicolons.') }}</p>
            </div>

            <div class="mt-16">
                <label
                    class="form-label">{{ t('pages.dashboard.fields.tags', 'Tags') }}</label>
                <input v-model="uploadForm.tags" type="text" class="codex-input"
                    :placeholder="t('pages.dashboard.placeholders.upload_tags', 'Example: cute, funny')">
            </div>

            <div class="mt-16">
                <label
                    class="form-label">{{ t('pages.dashboard.fields.description', 'Description') }}</label>
                <textarea v-model="uploadForm.desc" class="codex-input" rows="2"
                    :placeholder="t('pages.dashboard.placeholders.upload_desc', 'Describe this sticker...')"></textarea>
            </div>

            <div class="mt-16">
                <label class="form-label">{{ t('pages.dashboard.fields.overlay_text', '图上文字') }}</label>
                <input v-model="uploadForm.overlay_text" type="text" class="codex-input"
                    :placeholder="t('pages.dashboard.placeholders.overlay_text', '图上印的字')">
            </div>

            <div class="mt-16">
                <label class="form-label">{{ t('pages.dashboard.fields.character', '角色') }}</label>
                <select v-model="uploadForm.character" class="codex-input">
                    <option value="">{{ t('pages.dashboard.characters.unassigned', '未分配') }}</option>
                    <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name }}</option>
                </select>
            </div>

            <div class="mt-16">
                <label class="form-label">{{ t('pages.dashboard.fields.work', '作品') }}</label>
                <input v-model="uploadForm.work" type="text" class="codex-input" list="magpie-work-list"
                    :placeholder="t('pages.dashboard.placeholders.work', '出自哪部作品，如 孤独摇滚')">
            </div>

            <div v-if="uploadError" class="error-banner">
                {{ uploadError }}
            </div>

            <div class="modal-footer-actions">
                <button type="button" @click="closeUploadModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button type="submit" :disabled="uploading || !uploadFile" class="codex-btn primary" style="flex:1">
                    <span v-if="uploading">{{ t('pages.dashboard.actions.uploading', 'Uploading...') }}</span>
                    <span v-else>{{ t('pages.dashboard.actions.confirm_add', 'Confirm Add') }}</span>
                </button>
            </div>
        </form>
    </div>
</div>

<div v-if="batchUploadOpen" class="modal-overlay" data-modal-guard="batchUpload"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeBatchUploadModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-lg">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2 v-if="batchMode === 'reanalyze'">
                {{ t('pages.dashboard.modal.batch_reanalyze', '批量重新识别') }}
                <span class="reanalyze-scope-tag">{{ reanalyzeIsPending ? t('pages.dashboard.reanalyze.scope_pending', '待审核') : t('pages.dashboard.reanalyze.scope_library', '表情库') }}</span>
            </h2>
            <h2 v-else>{{ t('pages.dashboard.modal.batch_import', 'Batch Import Stickers') }}</h2>
            <button @click="closeBatchUploadModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <form @submit.prevent="submitBatchModal" class="modal-pad">
            <div v-if="!batchTaskId && batchMode !== 'reanalyze'" class="modal-branch">
                <div class="upload-area batch-upload-area" :class="{ 'is-drag-active': batchDragActive }"
                    @click="triggerBatchFileInput"
                    @dragenter="onBatchDragEnter"
                    @dragover="onBatchDragOver"
                    @dragleave="onBatchDragLeave"
                    @drop="onBatchDrop"
                    class="roomy">
                    <input v-if="!batchFolderMode" ref="batchFileInput" type="file" accept="image/*" multiple
                        @change="handleBatchFileSelect" class="native-file-input">
                    <input v-else ref="batchFolderInput" type="file" accept="image/*" webkitdirectory
                        @change="handleBatchFileSelect" class="native-file-input">

                    <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px" @click.stop>
                        <label
                            style="font-size:12px;color:var(--text-muted);cursor:pointer;display:flex;align-items:center;gap:4px">
                            <input type="checkbox" v-model="batchFolderMode" style="accent-color:var(--gold-primary)">
                            {{ t('pages.dashboard.batch.include_subfolders', 'Include subfolders') }}
                        </label>
                    </div>

                    <div v-if="batchFiles.length">
                        <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
                            <svg style="width:32px;height:32px;color:var(--gold-primary)" fill="none"
                                stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                                    d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                            </svg>
                            <div>
                                <p style="margin:0 0 4px 0;color:var(--gold-primary);font-family:'Cinzel',serif">{{ t('pages.dashboard.batch.selected_count', 'Selected {count} image(s)').replace('{count}', batchFiles.length) }}</p>
                                <p style="margin:0;color:var(--text-muted);font-size:0.85rem">{{ formatBatchSize() }}</p>
                            </div>
                        </div>
                        <div class="batch-file-list">
                            <div v-for="(file, idx) in batchFiles.slice(0, 8)" :key="idx" class="batch-file-item">
                                <img v-if="batchPreviews[idx]" :src="batchPreviews[idx]" class="batch-file-thumb">
                                <span class="batch-file-name">{{ file.name }}</span>
                            </div>
                            <div v-if="batchFiles.length > 8" class="batch-file-more">
                                {{ t('pages.dashboard.batch.more_count', '{count} more...').replace('{count}', batchFiles.length - 8) }}
                            </div>
                        </div>
                        <button type="button" @click.stop="clearBatchFiles" class="codex-btn"
                            style="margin-top:12px;font-size:0.8rem;padding:6px 12px">
                            {{ t('pages.dashboard.actions.clear_selection', 'Clear Selection') }}
                        </button>
                    </div>

                    <div v-else>
                        <svg style="width:48px;height:48px;margin:0 auto 16px auto;color:var(--gold-dim);opacity:0.5;display:block"
                            fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                                d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                        <p style="margin:0;color:var(--text-muted);font-family:'Cinzel',serif;text-align:center">{{ t('pages.dashboard.batch.drag_upload', 'Click or drag to upload multiple images') }}</p>
                        <p style="margin:8px 0 0;color:var(--text-muted);font-size:0.85rem;text-align:center">{{ t('pages.dashboard.batch.supported_formats', 'Supports PNG, JPG, GIF, WEBP, BMP') }}</p>
                    </div>
                </div>

                <div class="mt-20">
                    <label
                        class="form-label">{{ t('pages.dashboard.batch.default_category', 'Default Category') }} *</label>
                    <select v-model="batchUploadForm.emotion" class="codex-input"
                        :disabled="batchUploadForm.autoAnalyze" required>
                        <option value="">{{ t('pages.dashboard.placeholders.select_category', 'Select a category...') }}</option>
                        <option v-for="emo in availableEmotions" :key="emo.key" :value="emo.key">{{ emo.name || emo.key }}</option>
                    </select>
                    <p class="hint-text" style="margin:8px 0 0">{{ t('pages.dashboard.batch.default_category_hint', 'Images will be saved into this category unless auto analyze is enabled.') }}</p>
                </div>

                <div class="mt-16">
                    <label class="form-label">{{ t('pages.dashboard.fields.character', '角色') }}</label>
                    <select v-model="batchUploadForm.character" class="codex-input">
                        <option value="">{{ t('pages.dashboard.characters.unassigned', '未分配') }}</option>
                        <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name }}</option>
                    </select>
                    <p class="hint-text" style="margin:8px 0 0">{{ t('pages.dashboard.batch.character_hint', '这批图会打上该角色标记。可稍后在图库里再改。') }}</p>
                </div>

                <div class="mt-16">
                    <label class="form-label">{{ t('pages.dashboard.fields.work', '作品') }}</label>
                    <input v-model="batchUploadForm.work" type="text" class="codex-input" list="magpie-work-list"
                        :placeholder="t('pages.dashboard.placeholders.work', '出自哪部作品，如 孤独摇滚')">
                    <p class="hint-text" style="margin:8px 0 0">{{ t('pages.dashboard.batch.work_hint', '整批共用一个作品名，搜索表情包时会把它当成检索线索。') }}</p>
                </div>

                <div class="mt-16">
                    <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                        <input type="checkbox" v-model="batchUploadForm.autoAnalyze" class="codex-checkbox"
                            :disabled="batchUploadForm.emotion !== ''">
                        <span style="font-size:0.85rem;color:var(--text-main)">{{ t('pages.dashboard.batch.auto_analyze', 'Auto analyze each image and classify automatically') }}</span>
                    </label>
                    <p v-if="batchUploadForm.emotion !== ''"
                        style="margin:4px 0 0 24px;font-size:0.75rem;color:var(--gold-dim)">{{ t('pages.dashboard.batch.auto_analyze_disabled_hint', 'Clear the selected category before enabling auto analyze.') }}</p>
                </div>

                <div v-if="batchUploadForm.autoAnalyze" class="mt-16 batch-throttle-box">
                    <div class="batch-throttle-head">
                        <span>{{ t('pages.dashboard.batch.throttle_title', '识别速率') }}</span>
                        <button type="button" class="batch-throttle-reset" @click="resetBatchThrottle">
                            {{ t('pages.dashboard.batch.throttle_reset', '恢复默认') }}
                        </button>
                    </div>
                    <div class="batch-throttle-grid">
                        <div>
                            <label class="form-label sm">{{ t('pages.dashboard.batch.concurrency', '并发数') }}</label>
                            <input v-model.number="batchUploadForm.concurrency" type="number" min="1"
                                :max="batchDefaults.max_concurrency" step="1" class="codex-input">
                        </div>
                        <div>
                            <label class="form-label sm">{{ t('pages.dashboard.batch.rpm', '每分钟请求上限') }}</label>
                            <input v-model.number="batchUploadForm.rpm" type="number" min="0" max="600" step="5"
                                class="codex-input">
                        </div>
                    </div>
                    <p class="hint-text" style="margin:8px 0 0">
                        {{ t('pages.dashboard.batch.throttle_hint', '每张图都要调一次视觉模型。并发数和每分钟上限决定发得多快，调低可以避开上游 429 限流；每分钟上限填 0 表示不限速。遇到限流会自动退避重试，不会丢图。') }}
                    </p>
                    <p v-if="batchFiles.length" class="hint-text" style="margin:6px 0 0">
                        {{ t('pages.dashboard.batch.throttle_estimate', '预计约 {minutes} 分钟').replace('{minutes}', batchEstimateMinutes) }}
                    </p>
                </div>

                <div v-if="batchUploadError" class="error-banner">
                    {{ batchUploadError }}
                </div>

                <div class="modal-footer-actions">
                    <button type="button" @click="closeBatchUploadModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                    <button type="submit" :disabled="batchUploading || batchFiles.length === 0"
                        class="codex-btn primary" style="flex:1">
                        <span v-if="batchUploading">{{ t('pages.dashboard.actions.uploading', 'Uploading...') }}</span>
                        <span v-else>{{ t('pages.dashboard.batch.start_import', 'Start Import ({count})').replace('{count}', batchFiles.length) }}</span>
                    </button>
                </div>
            </div>

            <div v-else-if="!batchTaskId" class="modal-branch">
                <p class="hint-text" style="margin:0 0 16px">
                    <span v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.intro_pending', '对待审核池里的图片重新跑一遍视觉识别，补齐或刷新分类、标签、描述、场景、图上文字和情绪。只改待审核记录，不会自动通过审核。') }}</span>
                    <span v-else>{{ t('pages.dashboard.reanalyze.intro', '对已经入库的表情包重新跑一遍视觉识别，补齐或刷新标签、描述、场景、图上文字和情绪。') }}</span>
                </p>

                <div>
                    <label class="form-label">{{ t('pages.dashboard.reanalyze.target', '处理范围') }}</label>
                    <div class="reanalyze-target-list">
                        <label class="reanalyze-target" :class="{ 'is-disabled': reanalyzeSelectedCount === 0 }">
                            <input type="radio" value="selected" v-model="reanalyzeForm.target"
                                @change="onReanalyzeTargetPick"
                                :disabled="reanalyzeSelectedCount === 0">
                            <span>
                                <b v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.target_selected_pending', '当前勾选的待审核图片') }}</b>
                                <b v-else>{{ t('pages.dashboard.reanalyze.target_selected', '当前勾选的表情') }}</b>
                                <em>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', reanalyzeSelectedCount) }}</em>
                            </span>
                        </label>
                        <label class="reanalyze-target"
                            :class="{ 'is-disabled': !reanalyzeScanning && reanalyzeMissingCount === 0 }">
                            <input type="radio" value="missing" v-model="reanalyzeForm.target"
                                @change="onReanalyzeTargetPick"
                                :disabled="!reanalyzeScanning && reanalyzeMissingCount === 0">
                            <span>
                                <b>{{ t('pages.dashboard.reanalyze.target_missing', '只补缺失标注的') }}</b>
                                <em v-if="reanalyzeScanning">{{ t('pages.dashboard.reanalyze.counting', '统计中…') }}</em>
                                <em v-else>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', reanalyzeMissingCount) }}</em>
                            </span>
                        </label>
                        <label class="reanalyze-target"
                            :class="{ 'is-disabled': !reanalyzeScanning && reanalyzeNoDescCount === 0 }">
                            <input type="radio" value="no_desc" v-model="reanalyzeForm.target"
                                @change="onReanalyzeTargetPick"
                                :disabled="!reanalyzeScanning && reanalyzeNoDescCount === 0">
                            <span>
                                <b>{{ t('pages.dashboard.reanalyze.target_no_desc', '只补没有描述的') }}</b>
                                <em v-if="reanalyzeScanning">{{ t('pages.dashboard.reanalyze.counting', '统计中…') }}</em>
                                <em v-else>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', reanalyzeNoDescCount) }}</em>
                            </span>
                        </label>
                        <label v-if="!reanalyzeIsPending" class="reanalyze-target"
                            :class="{ 'is-disabled': !reanalyzeScanning && reanalyzeScan.semantics === 0 }">
                            <input type="radio" value="semantics" v-model="reanalyzeForm.target"
                                @change="onReanalyzeTargetPick"
                                :disabled="!reanalyzeScanning && reanalyzeScan.semantics === 0">
                            <span>
                                <b>{{ t('pages.dashboard.reanalyze.target_semantics', '补齐当前筛选中的语义') }}</b>
                                <em v-if="reanalyzeScanning">{{ t('pages.dashboard.reanalyze.counting', '统计中…') }}</em>
                                <em v-else>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', reanalyzeScan.semantics) }}</em>
                            </span>
                        </label>
                        <label class="reanalyze-target"
                            :class="{ 'is-disabled': !reanalyzeScanning && reanalyzeAllCount === 0 }">
                            <input type="radio" value="all" v-model="reanalyzeForm.target"
                                @change="onReanalyzeTargetPick"
                                :disabled="!reanalyzeScanning && reanalyzeAllCount === 0">
                            <span>
                                <b v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.target_all_pending', '全部待审核图片') }}</b>
                                <b v-else>{{ t('pages.dashboard.reanalyze.target_all', '全部表情包') }}</b>
                                <em v-if="reanalyzeScanning">{{ t('pages.dashboard.reanalyze.counting', '统计中…') }}</em>
                                <em v-else>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', reanalyzeAllCount) }}</em>
                            </span>
                        </label>
                    </div>
                    <p v-if="reanalyzeSwitchNote" class="hint-text reanalyze-note">{{ reanalyzeSwitchNote }}</p>
                    <p v-else-if="reanalyzeScanFailed" class="hint-text reanalyze-note">
                        {{ t('pages.dashboard.reanalyze.scan_failed', '张数没统计出来，可能是后端或网络出了问题。关掉弹窗重新打开可以再试一次。') }}
                    </p>
                    <p v-else-if="!reanalyzeScanning && reanalyzeAllCount === 0" class="hint-text reanalyze-note">
                        <span v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.empty_pending', '待审核池现在是空的，没有可以重新识别的图片。') }}</span>
                        <span v-else>{{ t('pages.dashboard.reanalyze.empty_library', '表情库现在是空的，没有可以重新识别的图片。') }}</span>
                    </p>
                    <p v-else-if="reanalyzeTargetEmptyNote" class="hint-text reanalyze-note">{{ reanalyzeTargetEmptyNote }}</p>
                    <p class="hint-text" style="margin:8px 0 0">
                        <span v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.target_hint_pending', '「缺失标注」指没有标签或没有描述的待审核图片，常见于识别失败或超时留下的记录。') }}</span>
                        <span v-else>{{ t('pages.dashboard.reanalyze.target_hint', '「缺失标注」指没有标签或没有描述的表情包，通常是手动上传或早期入库的。') }}</span>
                    </p>
                    <p class="hint-text" style="margin:4px 0 0">
                        {{ t('pages.dashboard.reanalyze.target_hint_no_desc', '「没有描述」是更窄的一档：只挑描述为空的，这类图基本搜不出来，值得优先补。') }}
                    </p>
                </div>

                <p v-if="reanalyzeForm.target === 'semantics'" class="hint-text reanalyze-note">
                    {{ t('pages.dashboard.reanalyze.semantics_hint', '只处理当前筛选中没有描述，或标签与场景都为空的图片。只填空字段，保留已有标注、分类和角色。') }}
                </p>
                <div v-else class="mt-16">
                    <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                        <input type="checkbox" v-model="reanalyzeForm.overwrite" class="codex-checkbox">
                        <span style="font-size:0.85rem;color:var(--text-main)">{{ t('pages.dashboard.reanalyze.overwrite', '覆盖已有标注') }}</span>
                    </label>
                    <p class="hint-text" style="margin:6px 0 0 24px">
                        {{ t('pages.dashboard.reanalyze.overwrite_hint', '不勾选时只填空白字段，已有的标签和描述保持不动；勾选后识别结果会直接替换旧内容。') }}
                    </p>
                    <label v-if="!reanalyzeIsPending" style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:10px">
                        <input type="checkbox" v-model="reanalyzeForm.autoCategory" class="codex-checkbox">
                        <span style="font-size:0.85rem;color:var(--text-main)">{{ t('pages.dashboard.reanalyze.auto_category', '自动改分类') }}</span>
                    </label>
                    <p v-if="!reanalyzeIsPending" class="hint-text" style="margin:6px 0 0 24px">
                        {{ t('pages.dashboard.reanalyze.auto_category_hint', '开启后，识别出的分类会直接应用到正式库；分类变化时会移动图片文件并更新索引。这个选项独立于「覆盖已有标注」。') }}
                    </p>
                </div>

                <div class="mt-16">
                    <label class="form-label">{{ t('pages.dashboard.reanalyze.limit', '本次最多处理') }}</label>
                    <input v-model.number="reanalyzeForm.limit" type="number" min="0" step="10" class="codex-input">
                    <p class="hint-text" style="margin:8px 0 0">
                        {{ t('pages.dashboard.reanalyze.limit_hint', '填 0 表示不额外限制。张数很多时建议分几批跑，方便中途检查效果。') }}
                    </p>
                </div>

                <div class="mt-16 batch-throttle-box">
                    <div class="batch-throttle-head">
                        <span>{{ t('pages.dashboard.batch.throttle_title', '识别速率') }}</span>
                        <button type="button" class="batch-throttle-reset" @click="resetReanalyzeThrottle">
                            {{ t('pages.dashboard.batch.throttle_reset', '恢复默认') }}
                        </button>
                    </div>
                    <div class="batch-throttle-grid">
                        <div>
                            <label class="form-label sm">{{ t('pages.dashboard.batch.concurrency', '并发数') }}</label>
                            <input v-model.number="reanalyzeForm.concurrency" type="number" min="1"
                                :max="batchDefaults.max_concurrency" step="1" class="codex-input">
                        </div>
                        <div>
                            <label class="form-label sm">{{ t('pages.dashboard.batch.rpm', '每分钟请求上限') }}</label>
                            <input v-model.number="reanalyzeForm.rpm" type="number" min="0" max="600" step="5"
                                class="codex-input">
                        </div>
                    </div>
                    <p class="hint-text" style="margin:8px 0 0">
                        {{ t('pages.dashboard.batch.throttle_hint', '每张图都要调一次视觉模型。并发数和每分钟上限决定发得多快，调低可以避开上游 429 限流；每分钟上限填 0 表示不限速。遇到限流会自动退避重试，不会丢图。') }}
                    </p>
                    <p v-if="reanalyzePlannedCount > 0" class="hint-text" style="margin:6px 0 0">
                        {{ t('pages.dashboard.batch.throttle_estimate', '预计约 {minutes} 分钟').replace('{minutes}', reanalyzeEstimateMinutes) }}
                    </p>
                </div>

                <p v-if="reanalyzeForm.target !== 'semantics'" class="hint-text" style="margin:12px 0 0">
                    <span v-if="reanalyzeIsPending">{{ t('pages.dashboard.reanalyze.category_note_pending', '待审核记录的分类只是一个待定字段，不对应真实目录，所以这里会连分类一起修正；等你点通过时才按最终分类归档。') }}</span>
                    <span v-else-if="reanalyzeForm.autoCategory">{{ t('pages.dashboard.reanalyze.category_note_auto', '已开启自动改分类：识别结果和当前分类不同时会移动文件并更新索引。批量任务里每一张都会先按 hash 重新定位，移动过程也会串行处理，避免并发抢路径。') }}</span>
                    <span v-else>{{ t('pages.dashboard.reanalyze.category_note', '默认不自动改分类。如果识别出的分类和现有分类不一致，会在结果里作为建议列出，你再决定要不要手动移动。') }}</span>
                </p>

                <div v-if="batchUploadError" class="error-banner">
                    {{ batchUploadError }}
                </div>

                <div class="modal-footer-actions">
                    <button type="button" @click="closeBatchUploadModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                    <button type="submit" :disabled="batchUploading || reanalyzePlannedCount === 0"
                        class="codex-btn primary" style="flex:1">
                        <span v-if="batchUploading">{{ t('pages.dashboard.actions.uploading', 'Uploading...') }}</span>
                        <span v-else>{{ t('pages.dashboard.reanalyze.start', '开始识别（{count} 张）').replace('{count}', reanalyzePlannedCount) }}</span>
                    </button>
                </div>
            </div>

            <div v-else class="modal-branch">
                <div style="text-align:center;margin-bottom:20px">
                    <div v-if="batchTaskStatus === 'queued' || batchTaskStatus === 'processing'" class="batch-spinner">
                        <svg style="width:48px;height:48px;animation:spin 1s linear infinite;color:var(--gold-primary)"
                            fill="none" viewBox="0 0 24 24">
                            <circle style="opacity:0.25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                            <path style="opacity:0.75" fill="currentColor"
                                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                    </div>
                    <div v-else-if="batchTaskStatus === 'paused'" style="color:var(--gold-primary)">
                        <svg style="width:48px;height:48px" fill="currentColor" viewBox="0 0 24 24">
                            <path d="M9 7h3v10H9zm6 0h3v10h-3z" />
                        </svg>
                    </div>
                    <div v-else-if="batchTaskStatus === 'completed'" style="color:#22c55e">
                        <svg style="width:48px;height:48px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
                        </svg>
                    </div>
                    <div v-else-if="batchTaskStatus === 'cancelled'" style="color:#f59e0b">
                        <svg style="width:48px;height:48px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                d="M18.364 5.636A9 9 0 105.636 18.364 9 9 0 0018.364 5.636zM5.636 5.636l12.728 12.728" />
                        </svg>
                    </div>
                    <div v-else style="color:#ef4444">
                        <svg style="width:48px;height:48px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </div>

                    <h3 style="margin:16px 0 8px;font-size:1.2rem;color:var(--text-main)">{{ batchStatusLabel }}</h3>

                    <p style="margin:0;color:var(--text-muted);font-size:0.9rem">
                        {{ batchTaskProcessed }} / {{ batchTaskTotal }}
                        <span v-if="batchTaskSuccess > 0" style="color:#22c55e">({{ batchTaskSuccess }} {{ t('pages.dashboard.batch.success', 'success') }})</span>
                        <span v-if="batchTaskFailed > 0" style="color:#ef4444">({{ batchTaskFailed }} {{ t('pages.dashboard.batch.failed_count', 'failed') }})</span>
                    </p>
                </div>

                <div style="margin-bottom:14px">
                    <div class="progress-bar">
                        <div class="progress-fill" :class="{ paused: batchTaskStatus === 'paused' }"
                            :style="{ width: batchProgressPercent + '%' }"></div>
                    </div>
                    <div class="batch-progress-meta">
                        <span>{{ batchProgressPercent }}%</span>
                        <span v-if="batchEtaText">{{ t('pages.dashboard.batch.eta', 'Remaining') }} {{ batchEtaText }}</span>
                    </div>
                </div>

                <div v-if="batchTaskCurrentFile" class="batch-current-file" :title="batchTaskCurrentFile">
                    <span class="batch-current-label">{{ t('pages.dashboard.batch.current_file', 'Current file') }}</span>
                    <span class="batch-current-name">{{ batchTaskCurrentFile }}</span>
                </div>

                <div class="batch-stat-grid">
                    <div class="batch-stat">
                        <span class="batch-stat-k">{{ t('pages.dashboard.batch.phase', 'Stage') }}</span>
                        <span class="batch-stat-v">{{ batchPhaseText }}</span>
                    </div>
                    <div class="batch-stat" v-if="batchTaskAutoAnalyze">
                        <span class="batch-stat-k">{{ t('pages.dashboard.batch.analyzed', 'Recognized') }}</span>
                        <span class="batch-stat-v">{{ batchTaskAnalyzed }}</span>
                    </div>
                    <div class="batch-stat" v-if="batchTaskAutoAnalyze">
                        <span class="batch-stat-k">{{ t('pages.dashboard.batch.throttle_current', 'Rate') }}</span>
                        <span class="batch-stat-v">{{ batchThrottleText }}</span>
                    </div>
                    <div class="batch-stat" :class="{ warn: batchTaskRateLimited > 0 }">
                        <span class="batch-stat-k">{{ t('pages.dashboard.batch.rate_limited', 'Throttled') }}</span>
                        <span class="batch-stat-v">{{ batchTaskRateLimited }}</span>
                    </div>
                    <div class="batch-stat" :class="{ warn: batchTaskRetried > 0 }">
                        <span class="batch-stat-k">{{ t('pages.dashboard.batch.retried', 'Retries') }}</span>
                        <span class="batch-stat-v">{{ batchTaskRetried }}</span>
                    </div>
                </div>

                <div v-if="batchFailures.length" class="batch-failure-list">
                    <div class="batch-failure-head">
                        {{ t('pages.dashboard.batch.failure_list', 'Failed items') }} ({{ batchFailures.length }})
                    </div>
                    <ul>
                        <li v-for="(item, idx) in batchFailures" :key="idx">
                            <span class="batch-failure-name">{{ item.filename }}</span>
                            <span class="batch-failure-reason">{{ item.reason }}</span>
                        </li>
                    </ul>
                </div>

                <div v-if="batchMode === 'reanalyze' && batchTaskProcessed > 0" class="reanalyze-outcome">
                    <div class="batch-stat-grid">
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.reanalyze.changed', '已更新标注') }}</span>
                            <span class="batch-stat-v">{{ reanalyzeChangedCount }}</span>
                        </div>
                        <div class="batch-stat" :class="{ warn: reanalyzeSuggestions.length > 0 }">
                            <span class="batch-stat-k">{{ t('pages.dashboard.reanalyze.suggested_category', '建议改分类') }}</span>
                            <span class="batch-stat-v">{{ reanalyzeSuggestions.length }}</span>
                        </div>
                        <div class="batch-stat" :class="{ warn: reanalyzeCategoryChanges.length > 0 }">
                            <span class="batch-stat-k">{{ t('pages.dashboard.reanalyze.category_changed', '已自动改分类') }}</span>
                            <span class="batch-stat-v">{{ reanalyzeCategoryChanges.length }}</span>
                        </div>
                    </div>
                    <div v-if="reanalyzeCategoryChanges.length" class="batch-failure-list">
                        <div class="batch-failure-head">
                            {{ t('pages.dashboard.reanalyze.category_changed_list', '已自动改分类') }}
                        </div>
                        <ul>
                            <li v-for="(item, idx) in reanalyzeCategoryChanges" :key="'mc' + idx">
                                <span class="batch-failure-name">{{ item.filename }}</span>
                                <span class="batch-failure-reason">{{ item.old_category || '—' }} → {{ item.new_category }}</span>
                            </li>
                        </ul>
                    </div>
                    <div v-if="reanalyzeSuggestions.length" class="batch-failure-list">
                        <div class="batch-failure-head">
                            {{ t('pages.dashboard.reanalyze.suggestion_list', '分类建议（不会自动改，可手动移动）') }}
                        </div>
                        <ul>
                            <li v-for="(item, idx) in reanalyzeSuggestions" :key="'sg' + idx">
                                <span class="batch-failure-name">{{ item.filename }}</span>
                                <span class="batch-failure-reason">{{ item.category || '—' }} → {{ item.suggested_category }}</span>
                            </li>
                        </ul>
                    </div>
                </div>

                <div v-if="batchUploadError" style="color:#ef4444;font-size:0.875rem;text-align:center;margin:12px 0">
                    {{ batchUploadError }}
                </div>

                <div class="batch-progress-actions">
                    <template v-if="batchTaskStatus === 'queued' || batchTaskStatus === 'processing'">
                        <button type="button" class="codex-btn" style="flex:1" :disabled="batchControlBusy"
                            @click="controlBatchTask('pause')">{{ t('pages.dashboard.batch.pause', 'Pause') }}</button>
                        <button type="button" class="codex-btn danger" style="flex:1" :disabled="batchControlBusy"
                            @click="controlBatchTask('cancel')">{{ t('pages.dashboard.batch.cancel', 'Stop') }}</button>
                    </template>
                    <template v-else-if="batchTaskStatus === 'paused'">
                        <button type="button" class="codex-btn primary" style="flex:1" :disabled="batchControlBusy"
                            @click="controlBatchTask('resume')">{{ t('pages.dashboard.batch.resume', 'Resume') }}</button>
                        <button type="button" class="codex-btn danger" style="flex:1" :disabled="batchControlBusy"
                            @click="controlBatchTask('cancel')">{{ t('pages.dashboard.batch.cancel', 'Stop') }}</button>
                    </template>
                    <template v-else>
                        <button type="button" @click="resetBatchUpload" class="codex-btn" style="flex:1">
                            <span v-if="batchTaskStatus === 'failed'">{{ t('pages.dashboard.actions.retry', 'Retry') }}</span>
                            <span v-else-if="batchMode === 'reanalyze'">{{ t('pages.dashboard.reanalyze.continue', '再跑一批') }}</span>
                            <span v-else>{{ t('pages.dashboard.batch.continue_import', 'Continue Import') }}</span>
                        </button>
                        <button type="button" @click="closeBatchUploadModal" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.done', 'Done') }}</button>
                    </template>
                </div>
            </div>
        </form>
    </div>
</div>

<div v-if="emotionsOpen" class="modal-overlay" data-modal-guard="emotions"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeEmotionsModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-lg">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.category_manager', 'Category Manager') }}</h2>
            <button @click="closeEmotionsModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-pad">
            <div style="background:var(--bg-main);padding:16px;margin-bottom:20px;border:1px solid var(--gold-dark)">
                <h3 style="margin:0 0 16px 0;font-size:0.9rem;color:var(--gold-primary);font-family:'Cinzel',serif">{{ t('pages.dashboard.categories.add_new', 'Add Category') }}</h3>
                <div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:12px">
                    <input v-model="newEmotion.key" :placeholder="t('pages.dashboard.placeholders.category_key', 'Key (e.g. happy)')" class="codex-input">
                    <input v-model="newEmotion.name" :placeholder="t('pages.dashboard.placeholders.category_name', 'Name (e.g. Happy)')" class="codex-input">
                    <input v-model="newEmotion.desc" :placeholder="t('pages.dashboard.placeholders.category_desc', 'Description (optional)')" class="codex-input">
                    <button @click="addEmotion" :disabled="!newEmotion.key || addingEmotion" class="codex-btn primary">
                        {{ addingEmotion ? '...' : t('pages.dashboard.actions.add', 'Add') }}
                    </button>
                </div>
            </div>

            <div style="display:flex;flex-direction:column;gap:8px;max-height:400px;overflow-y:auto">
                <div v-for="cat in availableEmotions" :key="cat.key"
                    style="display:flex;align-items:center;justify-content:space-between;padding:16px;background:var(--bg-slot);border:1px solid var(--gold-dark)">
                    <div>
                        <div style="display:flex;align-items:center;gap:12px;margin-bottom:4px">
                            <span style="font-family:'Cinzel',serif;color:var(--gold-primary);font-size:1.1rem">{{ cat.name || cat.key }}</span>
                            <span
                                style="font-size:0.75rem;color:var(--text-muted);background:var(--bg-main);padding:2px 8px;border:1px solid var(--gold-dark)">{{ cat.key }}</span>
                        </div>
                        <p style="margin:0;color:var(--text-muted);font-size:0.85rem;font-style:italic">{{ cat.desc || t('pages.dashboard.messages.no_description', 'No description') }}</p>
                    </div>
                    <button @click="deleteEmotion(cat)" :disabled="deletingEmotionKey === cat.key"
                        class="codex-btn danger">
                        {{ deletingEmotionKey === cat.key ? '...' : t('pages.dashboard.actions.delete', 'Delete') }}
                    </button>
                </div>

                <div v-if="availableEmotions.length === 0" class="empty-state" style="padding:40px">
                    <p>{{ t('pages.dashboard.empty.no_categories', 'No categories yet') }}</p>
                </div>
            </div>
        </div>
    </div>
</div>

<div v-if="charactersOpen" class="modal-overlay" data-modal-guard="characters"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeCharactersModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-lg">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.character_manager', '角色管理') }}</h2>
            <button @click="closeCharactersModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>
        <div class="modal-pad">
            <p class="hint-text" style="margin:0 0 16px">{{ t('pages.dashboard.characters.hint', '可在图片卡片中修正识别出的角色，也可以选中多张图片批量分配角色。') }}</p>
            <div style="background:var(--bg-main);padding:16px;margin-bottom:20px;border:1px solid var(--gold-dark)">
                <h3 style="margin:0 0 16px 0;font-size:0.9rem;color:var(--gold-primary);font-family:'Cinzel',serif">{{ t('pages.dashboard.actions.characters', '角色管理') }}</h3>
                <div class="character-create-row">
                    <input v-model="newCharacter.key" class="codex-input"
                        :placeholder="t('pages.dashboard.placeholders.character_key', '标识（如 neurosama）')">
                    <input v-model="newCharacter.name" class="codex-input"
                        :placeholder="t('pages.dashboard.placeholders.character_name', '显示名（如 Neuro-sama）')">
                    <button @click="addCharacter" :disabled="addingCharacter || !newCharacter.key" class="codex-btn primary">
                        {{ addingCharacter ? '...' : t('pages.dashboard.actions.add', '添加') }}
                    </button>
                </div>
            </div>
            <section class="persona-settings" aria-live="polite">
                <div v-if="personaSettings.status === 'error'" class="persona-setting-row">
                    <span>{{ t('pages.dashboard.characters.persona_error', '无法读取人格设置') }}</span>
                    <button class="codex-btn" @click="syncPersonaSettings()">{{ t('pages.dashboard.characters.retry', '重试') }}</button>
                </div>
                <template v-else>
                    <label class="persona-toggle">
                        <input type="checkbox" v-model="personaSettings.enabled" :disabled="personaSettings.status !== 'ready'">
                        {{ t('pages.dashboard.characters.persona_filter', '按人格筛选表情') }}
                    </label>
                    <template v-if="personaSettings.enabled">
                        <p class="hint-text">{{ t('pages.dashboard.characters.persona_hint', '仅使用当前角色和通用图，未绑定时按同名角色匹配。') }}</p>
                        <div class="persona-settings-list">
                            <label v-for="row in personaSettings.rows" :key="row.id" class="persona-setting-row">
                                <span>{{ row.id }}</span>
                                <select v-model="row.character" class="codex-input" :disabled="personaSettings.status !== 'ready'">
                                    <option :value="null">{{ t('pages.dashboard.characters.persona_auto', '按人格 ID 匹配') }}</option>
                                    <option value="">{{ t('pages.dashboard.characters.persona_shared', '仅通用图') }}</option>
                                    <option v-if="row.character && !characters.some(item => item.key === row.character)" :value="row.character" disabled>
                                        {{ row.character }} ({{ t('pages.dashboard.characters.removed', '当前角色已移除') }})
                                    </option>
                                    <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name || item.key }} · {{ item.key }}</option>
                                </select>
                            </label>
                            <span v-if="!personaSettings.rows.length" class="hint-text">{{ t('pages.dashboard.characters.persona_empty', '暂无可绑定的人格') }}</span>
                        </div>
                    </template>
                    <button v-if="personaDirty && personaSettings.status !== 'loading'" class="codex-btn primary"
                        :disabled="personaSettings.status !== 'ready'" @click="syncPersonaSettings(true)">
                        {{ personaSettings.status === 'saving' ? '…' : t('pages.dashboard.characters.persona_save', '保存人格设置') }}
                    </button>
                </template>
            </section>
            <div style="display:flex;flex-direction:column;gap:8px;max-height:400px;overflow-y:auto">
                <div v-for="item in characters" :key="item.key" class="character-list-row">
                    <div>
                        <div style="display:flex;align-items:center;gap:12px;margin-bottom:4px">
                            <span style="font-family:'Cinzel',serif;color:var(--gold-primary);font-size:1.1rem">{{ item.name || item.key }}</span>
                            <span style="font-size:0.75rem;color:var(--text-muted);background:var(--bg-main);padding:2px 8px;border:1px solid var(--gold-dark)">{{ item.key }}</span>
                        </div>
                        <p style="margin:0;color:var(--text-muted);font-size:0.85rem">{{ item.count || 0 }}</p>
                    </div>
                    <button @click="deleteCharacter(item)" :disabled="deletingCharacterKey === item.key" class="codex-btn danger">
                        {{ deletingCharacterKey === item.key ? '...' : t('pages.dashboard.actions.delete', '删除') }}
                    </button>
                </div>
                <div v-if="characters.length === 0" class="empty-state" style="padding:40px">
                    <p>{{ t('pages.dashboard.empty.no_characters', '还没有角色。先创建一个，再到图库里分配。') }}</p>
                </div>
            </div>
        </div>
    </div>
</div>

<div v-if="batchMoveOpen" class="modal-overlay" data-modal-guard="batchMove"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeBatchMoveModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-narrow">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.batch_move', 'Batch Move') }}</h2>
        </div>

        <div class="modal-pad">
            <p style="margin:0 0 16px 0;color:var(--text-muted)">{{ t('pages.dashboard.batch.selected_images', 'Selected {count} image(s)').replace('{count}', selectedImages.size) }}</p>

            <label
                class="form-label">{{ t('pages.dashboard.fields.target_category', 'Target Category') }}</label>
            <select v-model="batchTargetCategory" class="codex-input" style="margin-bottom:20px">
                <option value="">{{ t('pages.dashboard.placeholders.select', 'Select...') }}</option>
                <option v-for="cat in categories" :key="cat.key" :value="cat.key">{{ cat.name }}</option>
            </select>

            <div style="display:flex;gap:12px">
                <button @click="closeBatchMoveModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="confirmBatchMove" :disabled="!batchTargetCategory" class="codex-btn primary"
                    style="flex:1">{{ t('pages.dashboard.actions.confirm_move', 'Confirm Move') }}</button>
            </div>
        </div>
    </div>
</div>

<div v-if="batchWorkOpen" class="modal-overlay" data-modal-guard="batchWork"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeBatchWorkModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-narrow">
        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.batch_work', '批量填写作品') }}</h2>
        </div>
        <div class="modal-pad">
            <label class="form-label">{{ t('pages.dashboard.fields.work', '作品') }}</label>
            <input v-model="batchTargetWork" type="text" class="codex-input" list="magpie-work-list"
                style="margin-bottom:8px"
                :placeholder="t('pages.dashboard.placeholders.work', '出自哪部作品，如 孤独摇滚')">
            <p class="hint-text" style="margin:0 0 20px">{{ t('pages.dashboard.messages.batch_work_hint', '留空表示清除这批图的作品标注。') }}</p>
            <div style="display:flex;gap:12px">
                <button @click="closeBatchWorkModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="confirmBatchWork" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.save', 'Save') }}</button>
            </div>
        </div>
    </div>
</div>

<div v-if="batchCharacterOpen" class="modal-overlay" data-modal-guard="batchCharacter"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeBatchCharacterModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-narrow">
        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.batch_character', '批量分配角色') }}</h2>
        </div>
        <div class="modal-pad">
            <label class="form-label">{{ t('pages.dashboard.fields.character', '角色') }}</label>
            <select v-model="batchTargetCharacter" class="codex-input" style="margin-bottom:20px">
                <option value="">{{ t('pages.dashboard.characters.unassigned', '未分配') }}</option>
                <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name }}</option>
            </select>
            <div style="display:flex;gap:12px">
                <button @click="closeBatchCharacterModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="confirmBatchCharacter" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.save', 'Save') }}</button>
            </div>
        </div>
    </div>
</div>

<div v-if="batchScopeOpen" class="modal-overlay" data-modal-guard="batchScope"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeBatchScopeModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-narrow">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.batch_scope', 'Batch Scope') }}</h2>
        </div>

        <div class="modal-pad">
            <p style="margin:0 0 16px 0;color:var(--text-muted)">{{ t('pages.dashboard.batch.selected_images', 'Selected {count} image(s)').replace('{count}', selectedImages.size) }}</p>

            <label
                class="form-label">{{ t('pages.dashboard.fields.target_scope', 'Target Scope') }}</label>
            <select v-model="batchScopeMode" class="codex-input" style="margin-bottom:20px">
                <option value="public">{{ t('pages.dashboard.scope.public', 'Public') }}</option>
                <option value="local">{{ t('pages.dashboard.scope.local', 'Local only') }}</option>
            </select>
            <div class="form-hint">{{ t('pages.dashboard.batch.scope_hint', 'Images missing origin group info will be skipped when setting local scope.') }}</div>

            <div style="display:flex;gap:12px;margin-top:20px">
                <button @click="closeBatchScopeModal" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="confirmBatchScope" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.confirm_set', 'Confirm Set') }}</button>
            </div>
        </div>
    </div>
</div>

<div v-if="activeSection === 'library' && isBatchMode" class="batch-bar">
    <span style="font-family:'Cinzel',serif;color:var(--gold-bright);font-size:1rem">{{ t('pages.dashboard.batch.selected_short', 'Selected {count}').replace('{count}', selectedImages.size) }}</span>
    <span v-if="batchProgress" class="batch-progress">{{ batchProgress }}</span>
    <div style="width:1px;height:24px;background:var(--gold-dark)"></div>
    <button @click="toggleSelectAllPage" class="codex-btn select-all-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="images.length === 0">
        {{ allVisibleSelected ? '☐ ' + t('pages.dashboard.actions.deselect_page', 'Deselect page') : '☑ ' + t('pages.dashboard.actions.select_page', 'Select page') }}
    </button>
    <button v-if="total > pageSize" @click="selectAllResults" class="codex-btn select-all-btn"
        style="font-size:0.8rem;padding:8px 16px" :disabled="selectingAllResults">
        {{ t('pages.dashboard.actions.select_all_results', 'Select all {count}').replace('{count}', total) }}
    </button>
    <button v-if="selectedImages.size > 0" @click="clearSelection" class="codex-btn" style="font-size:0.8rem;padding:8px 16px">
        ✕ {{ t('pages.dashboard.actions.clear_selection', 'Clear selection') }}
    </button>
    <div style="width:1px;height:24px;background:var(--gold-dark)"></div>
    <button @click="openBatchMoveModal" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.move', 'Move') }}</button>
    <button @click="openBatchCharacterModal" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.assign_character', '分配角色') }}</button>
    <button @click="openBatchWorkModal" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.assign_work', '填写作品') }}</button>
    <button @click="openBatchReanalyzeModal('selected')" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.reanalyze', '重新识别') }}</button>
    <button @click="handleBatchDelete" class="codex-btn danger" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.delete', 'Delete') }}</button>
    <button @click="openBatchScopeModal" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.fields.scope', 'Scope') }}</button>
    <button @click="repairSelectedScope" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">{{ t('pages.dashboard.actions.repair_origin', 'Repair Origin') }}</button>
    <button @click="batchSetFavorite(true)" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">
        <svg style="width:14px;height:14px" fill="currentColor" viewBox="0 0 24 24">
            <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
        </svg>
        {{ t('pages.dashboard.actions.favorite', 'Favorite') }}
    </button>
    <button @click="batchSetFavorite(false)" class="codex-btn" style="font-size:0.8rem;padding:8px 16px"
        :disabled="selectedImages.size === 0">
        {{ t('pages.dashboard.actions.unfavorite', 'Remove Favorite') }}
    </button>
    <div style="width:1px;height:24px;background:var(--gold-dark)"></div>
    <button @click="toggleBatchMode" class="codex-btn icon-btn" style="width:32px;height:32px">
        <svg style="width:16px;height:16px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
        </svg>
    </button>
</div>

<div v-if="toastOpen" class="toast-notification" :class="toastType" @click="toastOpen = false" style="white-space:pre-line">
    <svg v-if="toastType === 'success'" class="toast-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
    <svg v-else-if="toastType === 'error'" class="toast-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 8v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
    </svg>
    <svg v-else class="toast-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
    <span>{{ toastMessage }}</span>
</div>

<div v-if="confirmOpen" class="modal-overlay" @click.self="onConfirmNo">
    <div class="modal-panel modal-narrow">
        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.confirm', 'Confirm Action') }}</h2>
        </div>
        <div class="modal-pad">
            <p style="margin:0 0 24px;color:var(--text-main);font-size:1rem;white-space:pre-line">{{ confirmMessage }}</p>
            <div style="display:flex;gap:12px">
                <button @click="onConfirmNo" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="onConfirmYes" class="codex-btn danger" style="flex:1">{{ t('pages.dashboard.actions.confirm', 'Confirm') }}</button>
            </div>
        </div>
    </div>
</div>

<!-- 审核区编辑弹窗（issue #87） -->
<div v-if="pendingEditOpen" class="modal-overlay" data-modal-guard="pendingEdit"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closePendingEdit)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.edit_pending', 'Edit Pending Sticker') }}</h2>
            <button @click="closePendingEdit" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                        d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-content">
            <div class="modal-pad" style="width:100%">
                <div style="max-width:520px;margin:0 auto">
                    <div class="pending-edit-preview"
                        style="display:flex;gap:16px;align-items:center;margin-bottom:20px;padding:12px;background:rgba(0,0,0,0.25);border-radius:6px">
                        <img v-if="pendingEditForm.hash && imageDataUrls[pendingEditForm.hash]"
                            :src="imageDataUrls[pendingEditForm.hash]"
                            style="width:96px;height:96px;object-fit:contain;border-radius:4px;background:#000">
                        <div v-else
                            style="width:96px;height:96px;border-radius:4px;background:#000;display:flex;align-items:center;justify-content:center;color:var(--text-muted);font-size:0.75rem">
                            {{ t('pages.dashboard.messages.no_preview', 'No preview') }}
                        </div>
                        <div style="flex:1;min-width:0">
                            <div style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.1em;color:var(--text-muted)">
                                {{ t('pages.dashboard.labels.hash', 'Hash') }}</div>
                            <div style="font-size:0.85rem;word-break:break-all;color:var(--text-main)">
                                {{ pendingEditForm.hash || '-' }}
                            </div>
                        </div>
                    </div>

                    <div v-if="singleReanalyze.text" class="reanalyze-note" :class="singleReanalyze.tone">
                        {{ singleReanalyze.text }}
                    </div>

                    <div style="margin-bottom:16px">
                        <label
                            class="form-label sm">
                            {{ t('pages.dashboard.fields.category', 'Category') }}
                        </label>
                        <select v-model="pendingEditForm.category" class="codex-input">
                            <option v-for="cat in categories" :key="cat.key" :value="cat.key">{{ cat.name }}</option>
                        </select>
                    </div>

                    <div style="margin-bottom:16px">
                        <label class="form-label sm">{{ t('pages.dashboard.fields.character', '角色') }}</label>
                        <select v-model="pendingEditForm.character" class="codex-input">
                            <option value="">{{ t('pages.dashboard.characters.unassigned', '未分配') }}</option>
                            <option v-for="item in characters" :key="item.key" :value="item.key">{{ item.name }}</option>
                        </select>
                    </div>

                    <div style="margin-bottom:16px">
                        <label class="form-label sm">{{ t('pages.dashboard.fields.work', '作品') }}</label>
                        <input v-model="pendingEditForm.work" type="text" class="codex-input" list="magpie-work-list"
                            :placeholder="t('pages.dashboard.placeholders.work', '出自哪部作品，如 孤独摇滚')">
                    </div>

                    <div style="margin-bottom:16px">
                        <label class="form-label sm">{{ t('pages.dashboard.fields.overlay_text', '图上文字') }}</label>
                        <input v-model="pendingEditForm.overlay_text" type="text" class="codex-input"
                            :placeholder="t('pages.dashboard.placeholders.overlay_text', '图上印的字')">
                    </div>

                    <div style="margin-bottom:16px">
                        <label
                            class="form-label sm">
                            {{ t('pages.dashboard.fields.scope', 'Scope') }}
                        </label>
                        <select v-model="pendingEditForm.scope_mode" class="codex-input">
                            <option value="public">{{ t('pages.dashboard.scope.public', 'Public') }}</option>
                            <option value="local">{{ t('pages.dashboard.scope.local', 'Local only') }}</option>
                        </select>
                    </div>

                    <div style="margin-bottom:16px">
                        <label
                            class="form-label sm">
                            {{ t('pages.dashboard.fields.description', 'Description') }}
                        </label>
                        <textarea v-model="pendingEditForm.desc" class="codex-input" rows="3"></textarea>
                    </div>

                    <div style="margin-bottom:16px">
                        <label
                            class="form-label sm">
                            {{ t('pages.dashboard.fields.tags', 'Tags') }}
                            ({{ t('pages.dashboard.messages.tag_separator_hint', 'comma separated') }})
                        </label>
                        <input v-model="pendingEditForm.tagsText" type="text" class="codex-input">
                    </div>

                    <div style="margin-bottom:8px">
                        <label
                            class="form-label sm">
                            {{ t('pages.dashboard.fields.scenes', 'Scenes') }}
                            ({{ t('pages.dashboard.messages.scene_separator_hint', 'comma separated') }})
                        </label>
                        <input v-model="pendingEditForm.scenesText" type="text" class="codex-input">
                    </div>
                </div>
            </div>
        </div>

        <div class="modal-actions">
            <button @click="closePendingEdit" class="codex-btn" style="flex:1">
                {{ t('pages.dashboard.actions.cancel', 'Cancel') }}
            </button>
            <button @click="reanalyzePendingItem" class="codex-btn" style="flex:1" :disabled="analyzing"
                :title="t('pages.dashboard.reanalyze.single_tip', '重新跑一次视觉识别；结果只填进编辑表单，点保存才会写入')">
                <span v-if="analyzing">{{ t('pages.dashboard.actions.analyzing', 'Analyzing...') }}</span>
                <span v-else>{{ t('pages.dashboard.actions.reanalyze', '重新识别') }}</span>
            </button>
            <button @click="savePendingEdit(false)" class="codex-btn" style="flex:1">
                {{ t('pages.dashboard.actions.save_only', 'Save') }}
            </button>
            <button @click="savePendingEdit(true)" class="codex-btn primary" style="flex:1">
                {{ t('pages.dashboard.actions.save_and_approve', 'Save & Approve') }}
            </button>
        </div>
    </div>
</div>

<div v-if="missingDescOpen" class="modal-overlay" data-modal-guard="missingDesc"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeMissingDescModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-lg">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.missing_desc.title', '识别失败检测') }}</h2>
            <button @click="closeMissingDescModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-content">
            <div class="modal-pad" style="width:100%">
                <p class="hint-text" style="margin:0 0 14px">
                    {{ t('pages.dashboard.missing_desc.intro', '这里列出描述为空的条目，也就是列表里显示「暂无描述」的那些，一般是识别超时、被限流或模型没返回内容留下的。描述是搜索的主要依据，空着就基本搜不出来。可以逐张手写补上，也可以整批交给「批量重新识别」。') }}
                </p>

                <div class="md-scope-tabs">
                    <button type="button" class="md-scope-tab" :class="{ active: missingDescScope === 'library' }"
                        @click="switchMissingDescScope('library')">
                        <b>{{ t('pages.dashboard.reanalyze.scope_library', '表情库') }}</b>
                        <em>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', missingDescCounts.library) }}</em>
                    </button>
                    <button type="button" class="md-scope-tab" :class="{ active: missingDescScope === 'pending' }"
                        @click="switchMissingDescScope('pending')">
                        <b>{{ t('pages.dashboard.reanalyze.scope_pending', '待审核') }}</b>
                        <em>{{ t('pages.dashboard.reanalyze.count', '{n} 张').replace('{n}', missingDescCounts.pending) }}</em>
                    </button>
                </div>

                <div v-if="missingDescLoading" class="md-empty">{{ t('pages.dashboard.missing_desc.loading', '正在检查…') }}</div>
                <div v-else-if="missingDescError" class="md-empty is-error">{{ missingDescError }}</div>
                <div v-else-if="missingDescItems.length === 0" class="md-empty">
                    {{ t('pages.dashboard.missing_desc.empty', '这一边没有描述为空的条目，挺好。') }}
                </div>
                <div v-else class="md-list">
                    <div v-for="item in missingDescItems" :key="missingDescKey(item)" class="md-row"
                        :class="{ 'is-done': missingDescDone[missingDescKey(item)] }">
                        <img v-if="imageDataUrls[item.hash]" :src="imageDataUrls[item.hash]" class="md-thumb" alt="">
                        <div v-else class="md-thumb md-thumb-empty">{{ t('pages.dashboard.messages.no_preview', 'No preview') }}</div>
                        <div class="md-row-body">
                            <div class="md-row-meta">
                                <span class="md-chip">{{ getCategoryName(item.category) }}</span>
                                <span v-if="item.work" class="md-chip">{{ item.work }}</span>
                                <span v-if="item.character" class="md-chip">{{ item.character }}</span>
                                <span v-for="tag in (item.tags || []).slice(0, 4)" :key="tag" class="md-chip">{{ tag }}</span>
                                <span v-if="!item.tags || item.tags.length === 0" class="md-chip warn">{{ t('pages.dashboard.missing_desc.no_tags', '连标签也没有') }}</span>
                            </div>
                            <textarea v-model="missingDescDrafts[missingDescKey(item)]" rows="2" class="codex-input"
                                :placeholder="t('pages.dashboard.missing_desc.placeholder', '写一句这张图在表达什么，例如「猫猫瞪大眼睛，一脸震惊」')"></textarea>
                        </div>
                        <div class="md-row-actions">
                            <span v-if="missingDescDone[missingDescKey(item)]" class="md-done-tag">{{ t('pages.dashboard.missing_desc.done', '已补') }}</span>
                            <button type="button" class="md-btn" @click="analyzeMissingDescRow(item)" :disabled="analyzing"
                                :title="t('pages.dashboard.missing_desc.analyze_tip', '重跑一次视觉识别，结果只填进输入框，确认后再点「仅保存」')">
                                <span v-if="analyzing">{{ t('pages.dashboard.actions.analyzing', 'Analyzing...') }}</span>
                                <span v-else>{{ t('pages.dashboard.missing_desc.analyze_one', '识别这张') }}</span>
                            </button>
                            <button type="button" class="md-btn primary" @click="saveMissingDesc(item)"
                                :disabled="missingDescSaving[missingDescKey(item)]">
                                {{ t('pages.dashboard.actions.save_only', 'Save') }}
                            </button>
                        </div>
                    </div>
                </div>

                <div v-if="missingDescPageCount > 1" class="md-pager">
                    <button type="button" class="md-btn" :disabled="missingDescPage <= 1"
                        @click="missingDescGoPage(missingDescPage - 1)">{{ t('pages.dashboard.pagination.prev', 'Previous') }}</button>
                    <span>{{ missingDescPage }} / {{ missingDescPageCount }}</span>
                    <button type="button" class="md-btn" :disabled="missingDescPage >= missingDescPageCount"
                        @click="missingDescGoPage(missingDescPage + 1)">{{ t('pages.dashboard.pagination.next', 'Next') }}</button>
                </div>

                <p v-if="missingDescTruncated" class="hint-text reanalyze-note">
                    {{ t('pages.dashboard.missing_desc.truncated', '待审核池共 {total} 条，本次只检查了最新的 {cap} 条。把这批处理完再打开一次，会接着往下检查。').replace('{total}', missingDescScanned).replace('{cap}', missingDescMaxItems) }}
                </p>
            </div>
        </div>

        <div class="modal-actions">
            <button type="button" @click="closeMissingDescModal" class="codex-btn">{{ t('pages.dashboard.actions.close', 'Close') }}</button>
            <button type="button" @click="startMissingDescBatch" :disabled="missingDescRemaining === 0"
                class="codex-btn primary">
                {{ t('pages.dashboard.missing_desc.batch', '批量重新识别这 {n} 张').replace('{n}', missingDescRemaining) }}
            </button>
        </div>
    </div>
</div>

<div v-if="sourceOpen" class="modal-overlay" data-modal-guard="source"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeSourceModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-lg">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.sources.title', '外部表情包源') }}</h2>
            <button @click="closeSourceModal" class="modal-close" :disabled="sourceBusy === 'upload' || sourceBusy === 'inspect'">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-content">
            <div class="modal-pad" style="width:100%">
                <p class="hint-text" style="margin:0 0 6px">
                    {{ t('pages.dashboard.sources.intro', '整份导入别人做好的表情包：先预检，看清有多少张、占多大、分了哪些类，确认后才写库。导入不会调用视觉模型，直接沿用包里自带的描述和标签，缺描述的可以事后用「识别失败」批量补。') }}
                </p>
                <p class="hint-text" style="margin:0 0 14px;opacity:.85">
                    {{ t('pages.dashboard.sources.safety', '安全说明：压缩包在解压前会检查体积、张数与解压后总大小，路径穿越和超大图会被拒；外部源导入的表情包不参与容量淘汰，不会被自动清理挤掉。') }}
                </p>

                <div v-if="sourceDefaults.enabled === false" class="md-empty is-error">
                    {{ t('pages.dashboard.sources.disabled', '外部源功能当前在配置里是关闭状态，打开「启用外部表情包源」后再来。') }}
                </div>

                <div class="source-input-grid">
                    <div class="source-card">
                        <div class="source-card-title">{{ t('pages.dashboard.sources.local_title', '本地压缩包') }}</div>
                        <p class="hint-text">{{ t('pages.dashboard.sources.local_hint', '选一个 .zip 或 .meme-pack，上传后立即预检。') }}</p>
                        <label class="codex-btn" style="width:100%;justify-content:center">
                            <input type="file" accept=".zip,.meme-pack" style="display:none"
                                :disabled="Boolean(sourceBusy) || sourceJobActive" @change="handleSourceFile">
                            {{ sourceFile ? sourceFile.name : t('pages.dashboard.sources.pick_file', '选择压缩包') }}
                        </label>
                    </div>

                    <div class="source-card">
                        <div class="source-card-title">{{ t('pages.dashboard.sources.github_title', 'GitHub 仓库') }}</div>
                        <p class="hint-text">{{ t('pages.dashboard.sources.github_hint', '填 owner/repo，或直接贴带分支、子目录的仓库链接。') }}</p>
                        <input v-model="sourceForm.github" type="text" class="codex-input"
                            :placeholder="t('pages.dashboard.sources.github_placeholder', 'owner/repo')"
                            :disabled="Boolean(sourceBusy) || sourceJobActive">
                        <button type="button" class="codex-btn" style="width:100%;justify-content:center"
                            :disabled="Boolean(sourceBusy) || sourceJobActive" @click="inspectGitHubSource">
                            {{ t('pages.dashboard.sources.inspect', '预检') }}
                        </button>
                    </div>

                    <div class="source-card">
                        <div class="source-card-title">{{ t('pages.dashboard.sources.http_title', 'HTTP 目录') }}</div>
                        <p class="hint-text">{{ t('pages.dashboard.sources.http_hint', '一个返回表情包清单 JSON 的 HTTPS 地址。默认只允许 HTTPS。') }}</p>
                        <input v-model="sourceForm.endpoint" type="text" class="codex-input"
                            placeholder="https://example.com/memes.json"
                            :disabled="Boolean(sourceBusy) || sourceJobActive">
                        <button type="button" class="codex-btn" style="width:100%;justify-content:center"
                            :disabled="Boolean(sourceBusy) || sourceJobActive" @click="inspectExternalApi">
                            {{ t('pages.dashboard.sources.inspect', '预检') }}
                        </button>
                    </div>
                </div>

                <div v-if="sourceBusy === 'upload'" class="md-empty" role="status" aria-live="polite">{{ t('pages.dashboard.sources.uploading', '正在上传压缩包…') }} {{ sourceUploadProgress }}%</div>
                <div v-else-if="sourceBusy === 'inspect'" class="md-empty">{{ t('pages.dashboard.sources.inspecting', '正在读取清单…') }}</div>
                <div v-if="sourceError" class="md-empty is-error">{{ sourceError }}</div>

                <div v-if="sourceInspection && !sourceJob" class="source-inspect">
                    <div class="batch-stat-grid">
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.pack_name', '名称') }}</span>
                            <span class="batch-stat-v">{{ sourceInspection.name || '—' }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.item_count', '张数') }}</span>
                            <span class="batch-stat-v">{{ sourceInspection.item_count || 0 }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.total_bytes', '体积') }}</span>
                            <span class="batch-stat-v">{{ formatBytes(sourceInspection.total_bytes || 0) }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.category_count', '分类数') }}</span>
                            <span class="batch-stat-v">{{ (sourceInspection.categories || []).length }}</span>
                        </div>
                    </div>

                    <p v-if="sourceInspection.manifest && (sourceInspection.manifest.license || sourceInspection.manifest.attribution)"
                        class="hint-text source-license">
                        {{ t('pages.dashboard.sources.license', '作者声明') }}:
                        <span v-if="sourceInspection.manifest.license">{{ sourceInspection.manifest.license }}</span>
                        <span v-if="sourceInspection.manifest.attribution"> · {{ sourceInspection.manifest.attribution }}</span>
                    </p>

                    <p v-if="sourceInspection.capacity && sourceInspection.capacity.would_exceed_limit" class="hint-text source-warn">
                        {{ t('pages.dashboard.sources.over_capacity', '导完会超过「最大表情包数量」上限（现有 {current} 张，上限 {limit} 张）。外部源的图不会被自动清理，但普通表情包可能被挤掉，建议先调高上限。').replace('{current}', sourceInspection.capacity.current).replace('{limit}', sourceInspection.capacity.configured_limit) }}
                    </p>

                    <ul v-if="(sourceInspection.warnings || []).length" class="source-warn-list">
                        <li v-for="(warn, idx) in sourceInspection.warnings" :key="'sw' + idx">{{ warn }}</li>
                    </ul>

                    <div v-if="(sourceInspection.categories || []).length" class="source-map-block">
                        <div class="source-card-title">{{ t('pages.dashboard.sources.category_map', '分类对应') }}</div>
                        <p class="hint-text">{{ t('pages.dashboard.sources.category_map_hint', '左边是包里的分类名，右边选它在本地对应哪一类。留「自动」就交给插件按名字和近义词猜，猜不中会落到兜底分类。') }}</p>
                        <div class="source-map-grid">
                            <div v-for="name in sourceInspection.categories" :key="'sm' + name" class="source-map-row">
                                <span class="md-chip">{{ name }}</span>
                                <select v-model="sourceCategoryMap[name]" class="codex-input">
                                    <option value="">{{ t('pages.dashboard.sources.map_auto', '自动') }}</option>
                                    <option v-for="cat in categories" :key="'smc' + name + cat.key" :value="cat.key">{{ cat.name }}</option>
                                </select>
                            </div>
                        </div>
                    </div>

                    <div v-if="sourceInspection.backup" class="source-map-block">
                        <div class="source-card-title">
                            {{ t('pages.dashboard.sources.backup_title', '识别到 meme神偷 备份包') }}
                        </div>
                        <p class="hint-text">
                            {{ t('pages.dashboard.sources.backup_hint', '这个包由 meme神偷 导出，带完整分析信息（描述 / 标签 / 场景 / 情绪 / 角色 / 作品 / 收藏 / 使用统计）。导入是「只增不覆盖」：图片已存在就跳过或按下面的开关补空字段。') }}
                        </p>
                        <label class="source-check">
                            <input type="checkbox" v-model="sourceForm.merge_existing">
                            <span>{{ t('pages.dashboard.sources.merge_existing', '只补空字段：已存在的图片只填缺少的描述 / 标签等，不覆盖已有内容') }}</span>
                        </label>
                        <label v-if="sourceInspection.pending_count > 0" class="source-check">
                            <input type="checkbox" v-model="sourceForm.restore_pending">
                            <span>{{ t('pages.dashboard.sources.restore_pending', '恢复待审核池（{n} 条）').replace('{n}', sourceInspection.pending_count) }}</span>
                        </label>
                        <label v-if="sourceInspection.backup_info && sourceInspection.backup_info.blacklist_count > 0" class="source-check">
                            <input type="checkbox" v-model="sourceForm.restore_blacklist">
                            <span>{{ t('pages.dashboard.sources.restore_blacklist', '恢复黑名单（{n} 条）').replace('{n}', sourceInspection.backup_info.blacklist_count) }}</span>
                        </label>
                    </div>

                    <div class="source-options">
                        <label class="source-check">
                            <input type="checkbox" v-model="sourceForm.review" :disabled="sourceDefaults.review_forced">
                            <span>{{ t('pages.dashboard.sources.review', '先进待审核，不直接入库') }}</span>
                        </label>
                        <p v-if="sourceDefaults.review_forced" class="hint-text">
                            {{ t('pages.dashboard.sources.review_forced', '配置里开了内容过滤，外部源一律先进待审核，这里不能关。') }}
                        </p>

                        <label class="source-field">
                            <span>{{ t('pages.dashboard.sources.scope', '可见范围') }}</span>
                            <select v-model="sourceForm.scope_mode" class="codex-input">
                                <option value="public">{{ t('pages.dashboard.scope.public', 'Public') }}</option>
                                <option value="local">{{ t('pages.dashboard.scope.local', 'Local only') }}</option>
                            </select>
                        </label>
                        <label v-if="sourceForm.scope_mode === 'local'" class="source-field">
                            <span>{{ t('pages.dashboard.sources.origin_target', '限定会话') }}</span>
                            <input v-model="sourceForm.origin_target" type="text" class="codex-input"
                                :placeholder="t('pages.dashboard.sources.origin_placeholder', '例如 group:123456，留空则只在导入处可见')">
                        </label>

                        <label class="source-check">
                            <input type="checkbox" v-model="sourceForm.assign_character">
                            <span>{{ t('pages.dashboard.sources.assign_character', '整批标成同一个角色') }}</span>
                        </label>
                        <label v-if="sourceForm.assign_character" class="source-field">
                            <span>{{ t('pages.dashboard.sources.character', '角色') }}</span>
                            <input v-model="sourceForm.character" type="text" class="codex-input"
                                list="magpie-character-list"
                                :placeholder="t('pages.dashboard.sources.character_placeholder', '填已有角色，或写一个新名字自动登记')">
                        </label>
                        <p v-else class="hint-text">
                            {{ t('pages.dashboard.sources.character_hint', '不勾选时，只有包里写的角色名恰好能对上你已登记的角色才会写入，对不上的原文留在来源信息里。') }}
                        </p>
                    </div>

                    <div v-if="(sourceInspection.items || []).length" class="source-preview">
                        <div class="source-card-title">{{ t('pages.dashboard.sources.preview', '内容抽样') }}</div>
                        <ul>
                            <li v-for="(item, idx) in sourceInspection.items" :key="'si' + idx">
                                <span class="md-chip">{{ item.category || '—' }}</span>
                                <span class="source-preview-name">{{ item.filename || item.id }}</span>
                                <span class="source-preview-desc">{{ item.description || t('pages.dashboard.messages.no_description', 'No description') }}</span>
                            </li>
                        </ul>
                        <p v-if="sourceInspection.truncated" class="hint-text">
                            {{ t('pages.dashboard.sources.truncated', '清单很长，这里只抽了前几条看看。') }}
                        </p>
                    </div>

                    <div class="batch-progress-actions">
                        <button type="button" class="codex-btn primary" style="flex:1"
                            :disabled="Boolean(sourceBusy) || !((sourceInspection.item_count || 0) + (sourceInspection.pending_count || 0) > 0)"
                            @click="startSourceImport">
                            {{ t('pages.dashboard.sources.start_import', '开始导入（{n} 张）').replace('{n}', (sourceInspection.item_count || 0) + (sourceInspection.pending_count || 0)) }}
                        </button>
                    </div>
                </div>

                <div v-if="sourceJob" class="source-progress">
                    <div class="batch-progress-meta">
                        <span>{{ sourceStatusLabel }}</span>
                        <span>{{ sourceJob.processed || 0 }} / {{ sourceJob.total || 0 }}</span>
                    </div>
                    <div class="progress-bar">
                        <div class="progress-fill" :class="{ paused: sourceJob.paused }"
                            :style="{ width: sourceProgressPercent + '%' }"></div>
                    </div>
                    <div class="batch-current-file" v-if="sourceJob.current_file">
                        <span class="batch-current-label">{{ t('pages.dashboard.batch.current_file', 'Current file') }}</span>
                        <span class="batch-current-name">{{ sourceJob.current_file }}</span>
                    </div>
                    <div class="batch-stat-grid">
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.batch.phase', 'Phase') }}</span>
                            <span class="batch-stat-v">{{ sourcePhaseText }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.imported', '已入库') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.imported || 0 }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.to_review', '进待审核') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.pending || 0 }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.duplicates', '重复跳过') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.duplicates || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(sourceJob.merged || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.merged', '补全字段') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.merged || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(sourceJob.pending_restored || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.pending_restored', '恢复待审核') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.pending_restored || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(sourceJob.pending_skipped || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.pending_skipped', '待审核池已满跳过') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.pending_skipped || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(sourceJob.blacklist_restored || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.sources.blacklist_restored', '恢复黑名单') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.blacklist_restored || 0 }}</span>
                        </div>
                        <div class="batch-stat" :class="{ warn: (sourceJob.failed || 0) > 0 }">
                            <span class="batch-stat-k">{{ t('pages.dashboard.batch.failed_count', 'Failed') }}</span>
                            <span class="batch-stat-v">{{ sourceJob.failed || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="sourceEtaText">
                            <span class="batch-stat-k">{{ t('pages.dashboard.batch.eta', 'ETA') }}</span>
                            <span class="batch-stat-v">{{ sourceEtaText }}</span>
                        </div>
                    </div>

                    <div v-if="sourceJobErrors.length" class="batch-failure-list">
                        <div class="batch-failure-head">
                            {{ t('pages.dashboard.batch.failure_list', 'Failed items') }} ({{ sourceJobErrors.length }})
                        </div>
                        <ul>
                            <li v-for="(item, idx) in sourceJobErrors" :key="'sje' + idx">
                                <span class="batch-failure-name">{{ item.id || item.filename || '-' }}</span>
                                <span class="batch-failure-reason">{{ item.error || item }}</span>
                            </li>
                        </ul>
                    </div>

                    <div v-if="(sourceJob.notes || []).length" class="hint-text">
                        <p v-for="(note, idx) in sourceJob.notes" :key="'sn' + idx" style="margin:4px 0">{{ note }}</p>
                    </div>

                    <div class="batch-progress-actions">
                        <template v-if="sourceJob.status === 'paused'">
                            <button type="button" class="codex-btn primary" style="flex:1" :disabled="Boolean(sourceBusy)"
                                @click="controlSourceJob('resume')">{{ t('pages.dashboard.batch.resume', 'Resume') }}</button>
                            <button type="button" class="codex-btn danger" style="flex:1" :disabled="Boolean(sourceBusy)"
                                @click="cancelSourceJob">{{ t('pages.dashboard.batch.cancel', 'Stop') }}</button>
                        </template>
                        <template v-else-if="sourceJobActive">
                            <button type="button" class="codex-btn" style="flex:1" :disabled="Boolean(sourceBusy)"
                                @click="controlSourceJob('pause')">{{ t('pages.dashboard.batch.pause', 'Pause') }}</button>
                            <button type="button" class="codex-btn danger" style="flex:1" :disabled="Boolean(sourceBusy)"
                                @click="cancelSourceJob">{{ t('pages.dashboard.batch.cancel', 'Stop') }}</button>
                        </template>
                        <template v-else>
                            <button type="button" class="codex-btn" style="flex:1" @click="sourceJob = null">
                                {{ t('pages.dashboard.sources.import_another', '再导一份') }}
                            </button>
                            <button type="button" class="codex-btn primary" style="flex:1" @click="closeSourceModal">
                                {{ t('pages.dashboard.actions.done', 'Done') }}
                            </button>
                        </template>
                    </div>
                </div>

                <div class="source-registry">
                    <div class="source-card-title">{{ t('pages.dashboard.sources.registry', '已登记的源') }}</div>
                    <div v-if="sourceLoading" class="md-empty">{{ t('pages.dashboard.sources.loading', '正在读取…') }}</div>
                    <div v-else-if="sourceList.length === 0" class="md-empty">
                        {{ t('pages.dashboard.sources.registry_empty', '还没有登记过的源。导入成功后会自动记下来，之后可以一键同步增量。') }}
                    </div>
                    <div v-else class="source-list">
                        <div v-for="source in sourceList" :key="source.source_id" class="source-row">
                            <div class="source-row-body">
                                <div class="source-row-title">
                                    {{ source.name || source.source_id }}
                                    <span class="md-chip">{{ sourceTypeLabel(source.source_type) }}</span>
                                    <span v-if="source.discovered" class="md-chip warn">{{ t('pages.dashboard.sources.discovered', '自动发现') }}</span>
                                    <span v-else-if="source.enabled === false" class="md-chip warn">{{ t('pages.dashboard.sources.paused_source', '已停用') }}</span>
                                </div>
                                <div class="source-row-meta">
                                    <span>{{ t('pages.dashboard.sources.item_count', '张数') }}: {{ source.item_count || 0 }}</span>
                                    <span class="source-row-endpoint">{{ source.endpoint || '—' }}</span>
                                </div>
                            </div>
                            <div class="source-row-actions">
                                <button type="button" class="md-btn" :disabled="Boolean(sourceBusy) || sourceJobActive"
                                    @click="inspectRegisteredSource(source)">{{ t('pages.dashboard.sources.inspect', '预检') }}</button>
                                <button type="button" class="md-btn primary" :disabled="Boolean(sourceBusy) || sourceJobActive"
                                    @click="syncSource(source)">
                                    <span v-if="source.discovered">{{ t('pages.dashboard.sources.import', '导入') }}</span>
                                    <span v-else>{{ t('pages.dashboard.sources.sync', '同步') }}</span>
                                </button>
                                <button v-if="!source.discovered" type="button" class="md-btn"
                                    :disabled="Boolean(sourceBusy) || sourceJobActive" @click="forgetSource(source)">
                                    {{ t('pages.dashboard.sources.forget', '移除') }}
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="modal-actions">
            <button type="button" @click="closeSourceModal" class="codex-btn" :disabled="sourceBusy === 'upload' || sourceBusy === 'inspect'">{{ t('pages.dashboard.actions.close', 'Close') }}</button>
        </div>
    </div>
</div>

<div v-if="exportOpen" class="modal-overlay" data-modal-guard="export"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeExportModal)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-narrow">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>

        <div class="modal-header">
            <h2>{{ t('pages.dashboard.export.title', '导出备份包') }}</h2>
            <button @click="closeExportModal" class="modal-close">
                <svg style="width:20px;height:20px" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                        d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>
        </div>

        <div class="modal-content">
            <div class="modal-pad" style="width:100%">
                <p class="hint-text">
                    {{ t('pages.dashboard.export.intro', '导出的压缩包带完整分析信息（描述 / 标签 / 场景 / 情绪 / 角色 / 作品 / 收藏 / 使用统计），可以用「外部源 → 上传压缩包」原样导入回来，也可以当整个表情库的备份。') }}
                </p>

                <template v-if="!exportTask">
                    <label class="source-check">
                        <input type="radio" value="all" v-model="exportForm.scope">
                        <span>{{ t('pages.dashboard.export.scope_all', '全部图库（{n} 张）').replace('{n}', stats.total || 0) }}</span>
                    </label>
                    <label class="source-check">
                        <input type="radio" value="filtered" v-model="exportForm.scope">
                        <span>{{ t('pages.dashboard.export.scope_filtered', '当前筛选结果（{n} 张）').replace('{n}', total || 0) }}</span>
                    </label>
                    <p v-if="exportForm.scope === 'filtered'" class="hint-text">
                        {{ t('pages.dashboard.export.filter_hint', '按列表当前条件导出：搜索词 / 分类 / 角色 / 收藏。') }}
                    </p>
                    <label class="source-check" v-if="(pendingStats.pending || 0) > 0">
                        <input type="checkbox" v-model="exportForm.include_pending">
                        <span>{{ t('pages.dashboard.export.include_pending', '包含待审核池（{n} 条）').replace('{n}', pendingStats.pending || 0) }}</span>
                    </label>
                    <label class="source-check">
                        <input type="checkbox" v-model="exportForm.include_blacklist">
                        <span>{{ t('pages.dashboard.export.include_blacklist', '包含黑名单') }}</span>
                    </label>
                </template>

                <div v-if="exportError" class="error-banner">{{ exportError }}</div>

                <div v-if="exportTask" class="source-progress">
                    <div class="batch-progress-meta">
                        <span>{{ exportStatusText }}</span>
                        <span>{{ exportTask.processed || 0 }} / {{ exportTask.total || 0 }}</span>
                    </div>
                    <div class="progress-bar">
                        <div class="progress-fill" :style="{ width: exportProgressPercent + '%' }"></div>
                    </div>
                    <div class="batch-current-file" v-if="exportTask.current_file">
                        <span class="batch-current-label">{{ t('pages.dashboard.batch.current_file', 'Current file') }}</span>
                        <span class="batch-current-name">{{ exportTask.current_file }}</span>
                    </div>
                    <div class="batch-stat-grid" v-if="exportTask.status === 'completed'">
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.export.stat_library', '图库') }}</span>
                            <span class="batch-stat-v">{{ exportTask.library || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(exportTask.pending || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.export.stat_pending', '待审核') }}</span>
                            <span class="batch-stat-v">{{ exportTask.pending || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(exportTask.blacklist || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.export.stat_blacklist', '黑名单') }}</span>
                            <span class="batch-stat-v">{{ exportTask.blacklist || 0 }}</span>
                        </div>
                        <div class="batch-stat" v-if="(exportTask.missing || 0) > 0">
                            <span class="batch-stat-k">{{ t('pages.dashboard.export.stat_missing', '跳过（文件缺失）') }}</span>
                            <span class="batch-stat-v">{{ exportTask.missing || 0 }}</span>
                        </div>
                        <div class="batch-stat">
                            <span class="batch-stat-k">{{ t('pages.dashboard.export.stat_size', '体积') }}</span>
                            <span class="batch-stat-v">{{ formatBytes(exportTask.bytes || 0) }}</span>
                        </div>
                    </div>
                    <p v-if="exportTask.status === 'completed'" class="hint-text">{{ exportTask.file_name }}</p>
                </div>

                <div style="display:flex;gap:12px;margin-top:20px">
                    <button v-if="!exportActive" type="button" class="codex-btn primary" style="flex:1"
                        :disabled="exportStarting" @click="startExport">
                        {{ exportTask && exportTask.status === 'completed' ? t('pages.dashboard.export.again', '重新导出') : t('pages.dashboard.export.start', '开始导出') }}
                    </button>
                    <button v-if="exportTask && exportTask.status === 'completed'" type="button"
                        class="codex-btn primary" style="flex:1"
                        :disabled="exportDownloading" @click="downloadExport">
                        {{ exportDownloading ? t('pages.dashboard.export.downloading', '正在下载…') : t('pages.dashboard.export.download', '下载备份包') }}
                    </button>
                    <button type="button" class="codex-btn" style="flex:1" @click="closeExportModal">
                        {{ t('pages.dashboard.actions.close', '关闭') }}
                    </button>
                </div>
            </div>
        </div>
    </div>
</div>

<div v-if="visionProvidersOpen" class="modal-overlay" data-modal-guard="visionProviders"
    @pointerdown.capture="onOverlayPointerDown" @click.self="onOverlayClick($event, closeVisionProviders)"
    @input.capture="onOverlayInput" @change.capture="onOverlayInput">
    <div class="modal-panel modal-md" role="dialog" aria-modal="true" aria-labelledby="vision-providers-title">
        <div class="modal-panel-corner-bl"></div>
        <div class="modal-panel-corner-br"></div>
        <div class="modal-header">
            <h2 id="vision-providers-title">{{ t('pages.dashboard.vision.title', 'Vision models') }}</h2>
            <button type="button" class="modal-close" :disabled="visionProvidersSaving" @click="closeVisionProviders"
                :aria-label="t('pages.dashboard.actions.close', 'Close')">×</button>
        </div>
        <div class="modal-pad">
            <p class="hint-text">{{ t('pages.dashboard.vision.hint', 'Select multiple vision models. They are tried in this order when a request fails, times out, or returns an unusable result. Saving also updates AstrBot plugin configuration.') }}</p>
            <p v-if="visionProvidersLoading" class="hint-text" role="status">{{ t('pages.dashboard.vision.loading', 'Loading models…') }}</p>
            <p v-if="visionProvidersError" class="reanalyze-note error" role="alert">{{ visionProvidersError }}</p>
            <template v-if="visionProvidersLoaded">
                <div class="vision-order-heading">
                    <h3>{{ t('pages.dashboard.vision.order', 'Attempt order') }}</h3>
                    <button type="button" class="codex-btn" :disabled="visionProvidersSaving || !visionProviderIds.length"
                        @click="useAutomaticVisionProviders">{{ t('pages.dashboard.vision.automatic', 'Automatic selection') }}</button>
                </div>
                <p v-if="!visionProviderIds.length" class="reanalyze-note">{{ t('pages.dashboard.vision.auto_hint', 'No explicit selection: use AstrBot’s global image-caption model, the current conversation model, then enabled models that declare image support. Recognition works without opening this page.') }}</p>
                <ol v-else class="vision-provider-order">
                    <li v-for="(id, index) in visionProviderIds" :key="id" class="vision-provider-row">
                        <span class="vision-provider-rank">{{ index + 1 }}</span>
                        <div class="vision-provider-label">
                            <strong>{{ visionProviderName(id) }}</strong>
                            <small v-if="visionProviderName(id) !== id">{{ id }}</small>
                            <small v-if="!isVisionProviderAvailable(id)">{{ t('pages.dashboard.vision.unavailable', 'Currently unavailable; kept in configuration.') }}</small>
                        </div>
                        <div class="vision-provider-controls">
                            <button type="button" class="codex-btn" :disabled="visionProvidersSaving || index === 0" @click="moveVisionProvider(index, -1)"
                                :aria-label="t('pages.dashboard.vision.move_up', 'Move up')" :title="t('pages.dashboard.vision.move_up', 'Move up')">↑</button>
                            <button type="button" class="codex-btn" :disabled="visionProvidersSaving || index === visionProviderIds.length - 1" @click="moveVisionProvider(index, 1)"
                                :aria-label="t('pages.dashboard.vision.move_down', 'Move down')" :title="t('pages.dashboard.vision.move_down', 'Move down')">↓</button>
                            <button type="button" class="codex-btn" :disabled="visionProvidersSaving" @click="toggleVisionProvider(id)"
                                :aria-label="t('pages.dashboard.vision.remove', 'Remove model')" :title="t('pages.dashboard.vision.remove', 'Remove model')">×</button>
                        </div>
                    </li>
                </ol>
                <h3 class="vision-model-heading">{{ t('pages.dashboard.vision.available', 'Available models') }}</h3>
                <div class="vision-provider-options">
                    <label v-for="provider in visionProviders" :key="provider.id" class="vision-provider-option">
                        <input type="checkbox" :checked="visionProviderIds.includes(provider.id)" :disabled="visionProvidersSaving"
                            @change="toggleVisionProvider(provider.id)">
                        <span>{{ provider.name || provider.id }}<small v-if="provider.name && provider.name !== provider.id">{{ provider.id }}</small></span>
                    </label>
                    <p v-if="!visionProviders.length" class="hint-text">{{ t('pages.dashboard.vision.no_models', 'No model providers are available. Add a vision-capable provider in AstrBot LLM settings.') }}</p>
                </div>
            </template>
            <div class="modal-footer-actions vision-footer">
                <button type="button" class="codex-btn" :disabled="visionProvidersSaving" @click="closeVisionProviders">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button v-if="!visionProvidersLoaded && !visionProvidersLoading" type="button" class="codex-btn" @click="openVisionProviders">{{ t('pages.dashboard.vision.retry', 'Reload') }}</button>
                <button type="button" class="codex-btn primary" :disabled="!visionProvidersLoaded || visionProvidersSaving" @click="saveVisionProviders">{{ visionProvidersSaving ? t('pages.dashboard.vision.saving', 'Saving…') : t('pages.dashboard.vision.save', 'Save order') }}</button>
            </div>
        </div>
    </div>
</div>

<div v-if="promptOpen" class="modal-overlay" @click.self="onPromptCancel">
    <div class="modal-panel modal-narrow">
        <div class="modal-header">
            <h2>{{ t('pages.dashboard.modal.input', 'Input') }}</h2>
        </div>
        <div class="modal-pad">
            <p style="margin:0 0 16px;color:var(--text-main);font-size:1rem">{{ promptMessage }}</p>
            <input v-model="promptValue" type="text" class="codex-input" @keyup.enter="onPromptOk">
            <div style="display:flex;gap:12px;margin-top:20px">
                <button @click="onPromptCancel" class="codex-btn" style="flex:1">{{ t('pages.dashboard.actions.cancel', 'Cancel') }}</button>
                <button @click="onPromptOk" class="codex-btn primary" style="flex:1">{{ t('pages.dashboard.actions.confirm', 'Confirm') }}</button>
            </div>
        </div>
    </div>
</div>`;
