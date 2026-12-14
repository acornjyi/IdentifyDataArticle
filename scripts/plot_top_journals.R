# 데이터 논문 수 상위 15개 저널 특성 시각화
#
# 입력: Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx
#       'AllDOIs' 시트(없으면 '최종통합' 시트)
# 출력: figures/top15_*.png, figures/top15_journal_stats.csv
#
# 실행: Rscript scripts/plot_top_journals.R  (프로젝트 루트에서)

pkgs <- c("readxl", "dplyr", "tidyr", "ggplot2", "forcats", "scales", "ggrepel")
missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(tidyr)
  library(ggplot2); library(forcats); library(scales); library(ggrepel)
})

xlsx <- "Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx"
out_dir <- "figures"
dir.create(out_dir, showWarnings = FALSE)

top_n <- 15
year_from <- 2000
last_year <- 2026          # 수집 시점(2026-09) 기준 부분 연도
recent <- 2021:2025        # 최근 5개 완결 연도

pub_colors <- c("Elsevier" = "#E9711C", "Springer Nature" = "#2A6EBB",
                "IUCr" = "#7B4FA0", "Pensoft" = "#3A9A5B", "OUP" = "#C0392B",
                "Copernicus" = "#1B9E9E", "F1000Research" = "#D4A017",
                "Caltech Library" = "#8C564B", "MDPI" = "#E377C2")

# 긴 저널명 축약 (그래프 표시용)
short_names <- c(
  "Acta Crystallographica E: Structure Reports Online" = "Acta Crystallographica E",
  "Database: The Journal of Biological Databases and Curation" = "Database (OUP)",
  "Atomic Data and Nuclear Data Tables" = "Atomic Data & Nuclear Data Tables"
)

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

dp_all <- raw |>
  transmute(publisher = `출판사-통제`,
            journal   = `저널명`,
            doi       = DOI,
            year      = as.integer(`출판연도`)) |>
  filter(!is.na(year)) |>
  distinct(doi, .keep_all = TRUE)
total_all <- nrow(dp_all)

top <- dp_all |> count(journal, publisher, sort = TRUE) |> slice_head(n = top_n)
dp <- dp_all |>
  semi_join(top, by = "journal") |>
  mutate(label = recode(journal, !!!short_names),
         label = factor(label, levels = rev(recode(top$journal, !!!short_names))),
         publisher = factor(publisher, levels = intersect(names(pub_colors), top$publisher)))

# ---- 저널별 요약 통계 ----
stats <- dp |>
  count(journal, label, publisher, year) |>
  group_by(journal, label, publisher) |>
  summarise(total = sum(n), first = min(year), last = max(year), active_years = n(),
            mean_per_year = sum(n) / n(), median_per_year = median(n),
            peak_year = year[which.max(n)], peak_n = max(n),
            recent_share = sum(n[year %in% recent]) / sum(n), .groups = "drop") |>
  mutate(share_all = total / total_all) |>
  arrange(desc(total))
write.csv(select(stats, -label), file.path(out_dir, "top15_journal_stats.csv"),
          row.names = FALSE, fileEncoding = "UTF-8")
print(select(stats, -journal), width = Inf)

# 1. 순위 막대 (전체 대비 비중 + 누적 비중)
rank_df <- stats |> mutate(cum_share = cumsum(share_all))
p1 <- ggplot(rank_df, aes(x = total, y = label, fill = publisher)) +
  geom_col(width = 0.72) +
  geom_text(aes(label = sprintf("%s (%.1f%%)", comma(total), share_all * 100)),
            hjust = -0.06, size = 3.4, family = font_family) +
  geom_text(aes(x = max(total) * 1.42, label = sprintf("%.1f%%", cum_share * 100)),
            hjust = 1, size = 3.2, colour = "grey45", family = font_family) +
  annotate("text", x = max(rank_df$total) * 1.42, y = top_n + 0.9, label = "Cumulative",
           hjust = 1, size = 3.2, colour = "grey45", fontface = "bold", family = font_family) +
  scale_x_continuous(labels = comma, expand = expansion(mult = c(0, 0.02)),
                     limits = c(0, max(rank_df$total) * 1.43)) +
  scale_y_discrete(expand = expansion(add = c(0.6, 1.4))) +
  scale_fill_manual(values = pub_colors, name = NULL) +
  labs(title = sprintf("Top %d journals by number of data papers", top_n),
       subtitle = sprintf("Parentheses = share of all %s data papers; right = cumulative share",
                          comma(total_all)),
       x = "Data papers", y = NULL, caption = caption_txt) +
  guides(fill = guide_legend(nrow = 2))
save_plot(p1, "top15_01_ranking.png", 11, 7.5)

# 2. 저널별 연도별 데이터 논문 수 (소형 다중 막대)
yr_df <- dp |>
  filter(year >= year_from, year <= last_year) |>
  count(label, publisher, year) |>
  mutate(partial = year == last_year,
         label = fct_rev(label))
p2 <- ggplot(yr_df, aes(year, n, fill = publisher, alpha = partial)) +
  geom_col(width = 0.85) +
  facet_wrap(~ label, ncol = 3, scales = "free_y") +
  scale_fill_manual(values = pub_colors, name = NULL) +
  scale_alpha_manual(values = c(`FALSE` = 1, `TRUE` = 0.4), guide = "none") +
  scale_x_continuous(breaks = seq(year_from, last_year, 5)) +
  scale_y_continuous(labels = comma) +
  labs(title = "Data papers per year for the top 15 journals",
       subtitle = sprintf("%d–%d; free y-axis per journal; faded bar = partial year %d",
                          year_from, last_year, last_year),
       x = NULL, y = "Data papers", caption = caption_txt) +
  guides(fill = guide_legend(nrow = 2)) +
  theme(panel.grid.major.x = element_blank())
save_plot(p2, "top15_02_yearly_small_multiples.png", 12, 13)

# 3. 저널 × 연도 히트맵
heat_df <- dp |>
  filter(year >= year_from, year <= last_year) |>
  count(label, year)
p3 <- ggplot(heat_df, aes(year, label, fill = n)) +
  geom_tile(colour = "white", linewidth = 0.4) +
  geom_text(aes(label = n, colour = n >= 120), size = 2.3, family = font_family) +
  scale_colour_manual(values = c(`FALSE` = "grey15", `TRUE` = "white"), guide = "none") +
  scale_fill_viridis_c(trans = "log10", labels = comma, name = "Data papers (log)",
                       option = "mako", direction = -1) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2), expand = c(0, 0)) +
  labs(title = "Data papers by journal and year",
       subtitle = sprintf("Top %d journals, %d–%d; blank = 0 papers", top_n, year_from, last_year),
       x = NULL, y = NULL, caption = caption_txt) +
  theme(panel.grid = element_blank(), legend.position = "right")
save_plot(p3, "top15_03_heatmap.png", 14, 7)

# 4. 출판 기간 · 최고 연도 · 연평균
p4 <- ggplot(stats, aes(y = label, colour = publisher)) +
  geom_segment(aes(x = first, xend = last, yend = label), linewidth = 1.6, alpha = 0.45) +
  geom_point(aes(x = first), size = 2) +
  geom_point(aes(x = last), size = 2) +
  geom_point(aes(x = peak_year, size = peak_n), shape = 21, fill = "white", stroke = 1.3) +
  geom_text(aes(x = last, label = sprintf("  %s/yr", comma(round(mean_per_year)))),
            hjust = 0, size = 3.2, colour = "grey25", family = font_family) +
  scale_colour_manual(values = pub_colors, name = NULL) +
  scale_size_area(max_size = 9, labels = comma, name = "Papers in peak year") +
  scale_x_continuous(breaks = seq(1970, last_year, 10),
                     expand = expansion(mult = c(0.02, 0.12))) +
  labs(title = "Publication span, peak year and annual output",
       subtitle = "Line = first to latest year; open circle = peak year; label = mean papers per active year",
       x = "Publication year", y = NULL, caption = caption_txt) +
  guides(colour = guide_legend(nrow = 2, override.aes = list(size = 3)),
         size = guide_legend(nrow = 1)) +
  theme(legend.box = "vertical")
save_plot(p4, "top15_04_span_peak.png", 11, 8)

# 5. 규모 vs. 최근 집중도 (기준선 = 전체 데이터 논문 중 최근 5년 비중)
recent_share_all <- mean(dp_all$year %in% recent)
p5 <- ggplot(stats, aes(mean_per_year, recent_share, colour = publisher)) +
  geom_hline(yintercept = recent_share_all, linetype = "dashed", colour = "grey60") +
  geom_point(aes(size = total), alpha = 0.8) +
  geom_text_repel(aes(label = label, point.size = sqrt(total) / 6), size = 3.3,
                  family = font_family, seed = 1, show.legend = FALSE,
                  box.padding = 0.6, min.segment.length = 0) +
  scale_x_log10(labels = comma) +
  scale_y_continuous(labels = percent, limits = c(0, 1)) +
  scale_colour_manual(values = pub_colors, name = NULL) +
  scale_size_area(max_size = 14, labels = comma, name = "Total data papers") +
  labs(title = "Output scale vs. recent momentum",
       subtitle = sprintf("y = share of each journal's papers published in %d–%d; dashed line = same share for all data papers (%.0f%%)",
                          min(recent), max(recent), recent_share_all * 100),
       x = "Mean data papers per active year (log)", y = "Share published in the last 5 full years",
       caption = caption_txt) +
  guides(colour = guide_legend(nrow = 2, override.aes = list(size = 4)),
         size = guide_legend(nrow = 1)) +
  theme(legend.box = "vertical")
save_plot(p5, "top15_05_scale_vs_momentum.png", 11, 8)

message("done: ", normalizePath(out_dir))
