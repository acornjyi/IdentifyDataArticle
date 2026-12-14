# 5개 출판사(Elsevier, Springer Nature, IUCr, Pensoft, OUP) 데이터 논문 특성 시각화
#
# 입력: Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx
#       'AllDOIs' 시트(없으면 '최종통합' 시트)
# 출력: figures/publisher_*.png, figures/publisher_journal_stats.csv
#
# 실행: Rscript scripts/plot_publisher_datajournals.R  (프로젝트 루트에서)

pkgs <- c("readxl", "dplyr", "tidyr", "ggplot2", "forcats", "scales")
missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(tidyr)
  library(ggplot2); library(forcats); library(scales)
})

xlsx <- "Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx"
out_dir <- "figures"
dir.create(out_dir, showWarnings = FALSE)

publishers <- c("Elsevier", "Springer Nature", "IUCr", "Pensoft", "OUP")
pub_colors <- c("Elsevier" = "#E9711C", "Springer Nature" = "#2A6EBB",
                "IUCr" = "#7B4FA0", "Pensoft" = "#3A9A5B", "OUP" = "#C0392B")
year_from <- 2000
last_year <- 2026  # 수집 시점(2026-09) 기준 부분 연도

# ---- 글꼴 (Windows: Calibri) ----
font_family <- ""
if (.Platform$OS.type == "windows") {
  windowsFonts(calibri = windowsFont("Calibri"))
  font_family <- "calibri"
}
theme_set(theme_minimal(base_size = 11, base_family = font_family) +
            theme(plot.title = element_text(face = "bold"),
                  plot.title.position = "plot",
                  panel.grid.minor = element_blank(),
                  strip.text = element_text(face = "bold"),
                  legend.position = "bottom"))
caption_txt <- sprintf("Source: %s · %d is a partial year (up to the collection date)", xlsx, last_year)

save_plot <- function(p, name, width, height) {
  ggsave(file.path(out_dir, name), p, width = width, height = height,
         dpi = 300, bg = "white")
  message("saved: ", name)
}

# ---- 데이터 읽기 ----
sheets <- excel_sheets(xlsx)
sheet <- if ("AllDOIs" %in% sheets) "AllDOIs" else "최종통합"
message("reading sheet: ", sheet)
raw <- read_excel(xlsx, sheet = sheet, col_types = "text")

dp <- raw |>
  transmute(publisher = `출판사-통제`,
            journal   = `저널명`,
            doi       = DOI,
            year      = as.integer(`출판연도`)) |>
  filter(publisher %in% publishers, !is.na(year)) |>
  distinct(doi, .keep_all = TRUE) |>
  mutate(publisher = factor(publisher, levels = publishers))

# ---- 1. 저널별 요약 통계 ----
journal_n <- dp |> count(publisher, journal, name = "n")

pub_stats <- journal_n |>
  group_by(publisher) |>
  summarise(journals = n(), total = sum(n), mean = mean(n), median = median(n),
            sd = sd(n), min = min(n), max = max(n),
            max_journal = journal[which.max(n)], .groups = "drop")
write.csv(pub_stats, file.path(out_dir, "publisher_journal_stats.csv"),
          row.names = FALSE, fileEncoding = "UTF-8")
print(pub_stats, width = Inf)

# 1a. 저널당 평균 (막대) + 최소~최대 범위 + 중앙값
p1 <- ggplot(pub_stats, aes(x = publisher, colour = publisher, fill = publisher)) +
  geom_col(aes(y = mean), alpha = 0.25, width = 0.6) +
  geom_linerange(aes(ymin = min, ymax = max), linewidth = 1) +
  geom_point(aes(y = min), size = 2.5, shape = 25) +
  geom_point(aes(y = max), size = 2.5, shape = 24) +
  geom_point(aes(y = median), size = 3, shape = 21, fill = "white", stroke = 1.2) +
  geom_text(aes(y = max, label = comma(max)), vjust = -1, size = 3.2, show.legend = FALSE) +
  geom_label(aes(y = mean, label = sprintf("Mean %s", comma(round(mean, 1)))),
             hjust = 0, nudge_x = 0.08, size = 3, colour = "grey20", fill = "white",
             linewidth = 0, family = font_family) +
  scale_x_discrete(labels = setNames(sprintf("%s\n(%d journals)", pub_stats$publisher,
                                             pub_stats$journals), pub_stats$publisher)) +
  scale_y_log10(labels = comma, expand = expansion(mult = c(0, 0.15))) +
  scale_colour_manual(values = pub_colors, guide = "none") +
  scale_fill_manual(values = pub_colors, guide = "none") +
  labs(title = "Data papers per journal by publisher: mean, median, min and max",
       subtitle = "Bar = mean, ○ = median, ▲/▼ = max/min (log scale)",
       x = NULL, y = "Data papers per journal (log)", caption = caption_txt)
save_plot(p1, "publisher_01_mean_min_max.png", 9, 6)

# 1b. 저널별 분포 (박스플롯 + 개별 저널)
p2 <- ggplot(journal_n, aes(x = publisher, y = n, colour = publisher)) +
  geom_boxplot(outlier.shape = NA, width = 0.55, fill = NA) +
  geom_jitter(width = 0.18, height = 0, alpha = 0.6, size = 2) +
  # 로그 축에서 stat_summary는 기하평균이 되므로 산술평균을 직접 표시
  geom_point(data = pub_stats, aes(y = mean), shape = 23, size = 3.5,
             fill = "white", colour = "black") +
  scale_y_log10(labels = comma) +
  scale_colour_manual(values = pub_colors, guide = "none") +
  labs(title = "Distribution of data papers per journal by publisher",
       subtitle = "Dot = individual journal, ◇ = mean (log scale)",
       x = NULL, y = "Data papers per journal (log)", caption = caption_txt)
save_plot(p2, "publisher_02_journal_distribution.png", 9, 6)

# 1c. 출판사 내 저널별 데이터 논문 수 (상위 10종 + 기타)
top_k <- 10
journal_top <- journal_n |>
  group_by(publisher) |>
  arrange(desc(n), .by_group = TRUE) |>
  mutate(rank = row_number(),
         others = sum(rank > top_k),
         label = if_else(rank <= top_k, journal,
                         sprintf("Others (%d journals)", first(others)))) |>
  group_by(publisher, label) |>
  summarise(n = sum(n), is_other = any(rank > top_k), .groups = "drop") |>
  group_by(publisher) |>
  mutate(share = n / sum(n),
         label = fct_reorder(paste(label, publisher, sep = "___"), n)) |>
  ungroup()

p3 <- ggplot(journal_top, aes(x = n, y = label, fill = publisher)) +
  geom_col(aes(alpha = is_other), width = 0.7) +
  geom_text(aes(label = sprintf("%s (%.0f%%)", comma(n), share * 100)),
            hjust = -0.08, size = 2.9) +
  facet_wrap(~ publisher, scales = "free", ncol = 2) +
  scale_y_discrete(labels = function(x) sub("___.*$", "", x)) +
  scale_x_continuous(labels = comma, expand = expansion(mult = c(0, 0.35))) +
  scale_fill_manual(values = pub_colors, guide = "none") +
  scale_alpha_manual(values = c(`FALSE` = 0.9, `TRUE` = 0.4), guide = "none") +
  labs(title = sprintf("Data papers by journal within each publisher (top %d)", top_k),
       subtitle = "Parentheses = share within publisher",
       x = "Data papers", y = NULL, caption = caption_txt)
save_plot(p3, "publisher_03_journals_ranked.png", 13, 11)

# ---- 2. 연도별 추이 ----
dp_recent <- dp |> filter(year >= year_from, year <= last_year)

# 2a. 출판사별 연도별 데이터 논문 수
pub_year <- dp_recent |>
  count(publisher, year) |>
  complete(publisher, year = year_from:last_year, fill = list(n = 0))

p4 <- ggplot(pub_year, aes(year, n, colour = publisher)) +
  annotate("rect", xmin = last_year - 0.5, xmax = last_year + 0.5,
           ymin = -Inf, ymax = Inf, fill = "grey90", alpha = 0.6) +
  geom_line(linewidth = 1) +
  geom_point(size = 1.6) +
  scale_colour_manual(values = pub_colors, name = NULL) +
  scale_y_continuous(labels = comma) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
  labs(title = "Data papers per year by publisher",
       subtitle = sprintf("%d–%d (shaded = partial year)", year_from, last_year),
       x = NULL, y = "Data papers", caption = caption_txt)
save_plot(p4, "publisher_04_yearly_by_publisher.png", 10, 6)

# 2b. 연도별 '활동 저널당' 평균 데이터 논문 수 (해당 연도에 1편 이상 낸 저널 기준)
pub_year_mean <- dp_recent |>
  count(publisher, journal, year) |>
  group_by(publisher, year) |>
  summarise(active = n(), mean = mean(n), min = min(n), max = max(n), .groups = "drop")

p5 <- ggplot(pub_year_mean, aes(year, mean, colour = publisher, fill = publisher)) +
  geom_ribbon(aes(ymin = min, ymax = max), alpha = 0.15, colour = NA) +
  geom_line(linewidth = 0.9) +
  geom_point(aes(size = active), alpha = 0.8) +
  facet_wrap(~ publisher, ncol = 3, scales = "free_y") +
  scale_colour_manual(values = pub_colors, guide = "none") +
  scale_fill_manual(values = pub_colors, guide = "none") +
  scale_size_area(max_size = 4, name = "Active journals") +
  scale_y_continuous(labels = comma) +
  scale_x_continuous(breaks = seq(year_from, last_year, 5)) +
  labs(title = "Mean data papers per active journal by year",
       subtitle = "Line = mean, band = min–max, dot size = journals active that year",
       x = NULL, y = "Data papers per journal", caption = caption_txt) +
  theme(legend.position = c(0.85, 0.2))
save_plot(p5, "publisher_05_yearly_mean_per_journal.png", 12, 7)

# 2c. 저널별 연도별 데이터 논문 수 — 누적 영역 (출판사별 상위 5종 + 기타)
top_area <- 5
journal_rank <- journal_n |>
  group_by(publisher) |>
  mutate(rank = rank(-n, ties.method = "first")) |>
  ungroup() |>
  select(publisher, journal, rank)

area_df <- dp_recent |>
  left_join(journal_rank, by = c("publisher", "journal")) |>
  mutate(group = if_else(rank <= top_area, journal, "Others")) |>
  count(publisher, group, year) |>
  complete(nesting(publisher, group), year = year_from:last_year, fill = list(n = 0))

plot_area <- function(pub) {
  d <- area_df |>
    filter(publisher == pub) |>
    mutate(group = fct_reorder(group, n, sum, .desc = TRUE))
  if ("Others" %in% d$group) d$group <- fct_relevel(d$group, "Others", after = Inf)
  ggplot(d, aes(year, n, fill = group)) +
    geom_area(colour = "white", linewidth = 0.2) +
    scale_fill_brewer(palette = "Set2", name = NULL) +
    scale_y_continuous(labels = comma) +
    scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
    labs(title = sprintf("%s: data papers per year by journal", pub),
         subtitle = sprintf("Top %d journals + others (stacked)", top_area),
         x = NULL, y = "Data papers", caption = caption_txt) +
    guides(fill = guide_legend(ncol = 2))
}
for (pub in publishers) {
  slug <- tolower(gsub("[^A-Za-z]+", "_", pub))
  save_plot(plot_area(pub), sprintf("publisher_06_area_%s.png", slug), 10, 6)
}

# 2d. 저널 × 연도 히트맵 (출판사별 상위 10종)
heat_df <- dp_recent |>
  inner_join(filter(journal_rank, rank <= top_k), by = c("publisher", "journal")) |>
  count(publisher, journal, year) |>
  mutate(journal = fct_reorder(paste(journal, publisher, sep = "___"), n, sum))

p7 <- ggplot(heat_df, aes(year, journal, fill = n)) +
  geom_tile(colour = "white", linewidth = 0.3) +
  facet_grid(publisher ~ ., scales = "free_y", space = "free_y") +
  scale_y_discrete(labels = function(x) sub("___.*$", "", x)) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2), expand = c(0, 0)) +
  scale_fill_viridis_c(trans = "log10", labels = comma, name = "Data papers (log)",
                       option = "mako", direction = -1) +
  labs(title = "Data papers by journal and year",
       subtitle = sprintf("Top %d journals per publisher; blank = 0 papers", top_k),
       x = NULL, y = NULL, caption = caption_txt) +
  theme(panel.grid = element_blank(), strip.text.y = element_text(angle = 0),
        legend.position = "right", axis.text.y = element_text(size = 8))
save_plot(p7, "publisher_07_heatmap_journal_year.png", 13, 14)

# ---- 3. 저널 활동 기간 ----
span_df <- dp |>
  inner_join(filter(journal_rank, rank <= top_k), by = c("publisher", "journal")) |>
  group_by(publisher, journal) |>
  summarise(first = min(year), last = max(year), n = n(), .groups = "drop") |>
  mutate(journal = fct_reorder(paste(journal, publisher, sep = "___"), first, .desc = TRUE))

p8 <- ggplot(span_df, aes(y = journal, colour = publisher)) +
  geom_segment(aes(x = first, xend = last, yend = journal), linewidth = 1.2, alpha = 0.6) +
  geom_point(aes(x = first), size = 2) +
  geom_point(aes(x = last, size = n)) +
  facet_grid(publisher ~ ., scales = "free_y", space = "free_y") +
  scale_y_discrete(labels = function(x) sub("___.*$", "", x)) +
  scale_colour_manual(values = pub_colors, guide = "none") +
  scale_size_area(max_size = 7, labels = comma, name = "Total data papers") +
  labs(title = "Publication span of data papers by journal (first to latest year)",
       subtitle = sprintf("Top %d journals per publisher", top_k),
       x = "Publication year", y = NULL, caption = caption_txt) +
  theme(strip.text.y = element_text(angle = 0), axis.text.y = element_text(size = 8),
        legend.position = "right")
save_plot(p8, "publisher_08_journal_active_span.png", 12, 14)

message("done: ", normalizePath(out_dir))
