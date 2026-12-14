# 데이터 저널의 등장과 퇴장(evolution of data journals) 시각화
#
# 입력: Extnd_List of data journals_20280902.xlsx  (L1~L7 목록 + 'Merged' 시트)
#       Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx ('AllDOIs' 시트: 저널별 데이터논문 출판연도)
# 출력: figures/je_*.png, figures/je_*.csv
#
# 두 가지 관점:
#   (1) 목록 관점 — 2012~2026년에 작성된 7개 데이터저널 목록에 어떤 저널이 새로 등장/유지되었나
#   (2) 출판 관점 — 저널별 첫/마지막 데이터논문 연도로 본 진입(entry)과 이탈(exit)
#
# 실행: Rscript scripts/plot_journal_evolution.R  (프로젝트 루트에서)

pkgs <- c("readxl", "dplyr", "tidyr", "ggplot2", "forcats", "scales", "stringr")
missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(tidyr); library(ggplot2)
  library(forcats); library(scales); library(stringr)
})

list_xlsx <- "Extnd_List of data journals_20280902.xlsx"
doi_xlsx  <- "Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx"
out_dir   <- "figures"
dir.create(out_dir, showWarnings = FALSE)

year_from <- 2000
last_year <- 2026          # 수집 시점(2026-09) 기준 부분 연도

# 목록별 작성(갱신) 연도 — 'Info' 시트 기준
list_info <- tribble(
  ~list,     ~year, ~creator,
  "L1",      2012,  "Callaghan (PREPARDE)",
  "L2",      2014,  "Akers",
  "L5",      2019,  "ISKO",
  "L6",      2022,  "Jung",
  "L3_Jena", 2025,  "Univ. Jena",
  "L4_GBIF", 2026,  "GBIF",
  "L7",      2026,  "Springer Nature Discover"
) |>
  mutate(label = sprintf("%s\n%s (%d)", str_remove(list, "_.*"), creator, year),
         label = factor(label, levels = label))

# 출판 상태: 마지막 데이터논문 연도 기준
status_levels <- c("Active (last data paper 2025–2026)", "Fading (last data paper 2023–2024)",
                   "Inactive (last data paper ≤ 2022)", "Not in the DOI collection")
status_colors <- setNames(c("#2E8B57", "#E8A317", "#B03A2E", "#BDBDBD"), status_levels)
status_of <- function(last) case_when(
  is.na(last)  ~ status_levels[4],
  last >= 2025 ~ status_levels[1],
  last >= 2023 ~ status_levels[2],
  TRUE         ~ status_levels[3])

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
                  strip.text = element_text(face = "bold", hjust = 0),
                  legend.position = "bottom",
                  plot.margin = margin(5.5, 18, 5.5, 5.5)))
caption_txt <- sprintf("Sources: %s (journal lists); %s (data-paper DOIs, collected Sep 2026)",
                       list_xlsx, doi_xlsx)

save_plot <- function(p, name, width, height) {
  ggsave(file.path(out_dir, name), p, width = width, height = height, dpi = 300, bg = "white")
  message("saved: ", name)
}
write_out <- function(d, name) write.csv(d, file.path(out_dir, name), row.names = FALSE, fileEncoding = "UTF-8")

# ---- 데이터 읽기 ----
# (2) 저널별 데이터논문 연도
dois <- read_excel(doi_xlsx, sheet = "AllDOIs", col_types = "text") |>
  transmute(journal = `저널명`, publisher = `출판사-통제`, doi = DOI, year = as.integer(`출판연도`)) |>
  filter(!is.na(year)) |>
  distinct(doi, .keep_all = TRUE)

journal_years <- dois |> count(journal, year, name = "n")
journals <- dois |>
  group_by(journal) |>
  summarise(publisher = first(publisher), papers = n(),
            first = min(year), last = max(year),
            active_years = n_distinct(year), .groups = "drop") |>
  mutate(status = factor(status_of(last), levels = status_levels))
write_out(journals |> arrange(first, journal), "je_journal_lifecycle.csv")

# (1) 통합 목록: 저널 × 수록 목록
merged <- read_excel(list_xlsx, sheet = "Merged") |>
  transmute(title = `Journal Title`,
            journal = coalesce(`DP>0`, `Journal Title`),   # DOI 데이터의 저널명과 연결
            lists = `Source lists`)
membership <- merged |>
  separate_longer_delim(lists, delim = ",") |>
  mutate(list = str_trim(lists)) |>
  inner_join(list_info, by = "list") |>
  left_join(journals |> select(journal, last), by = "journal") |>
  mutate(status = factor(status_of(last), levels = status_levels))
message(sprintf("journals with DOIs: %d; merged list titles: %d; list memberships: %d",
                nrow(journals), nrow(merged), nrow(membership)))

# ---- 1. 목록별 신규 vs 기존 수록 ----
# 같은 연도(2026)의 L4/L7은 목록 순서(GBIF → Discover)대로 처리
first_listed <- membership |>
  group_by(title) |>
  summarise(first_label = levels(label)[min(as.integer(label))], .groups = "drop")
snap <- membership |>
  left_join(first_listed, by = "title") |>
  mutate(kind = if_else(as.character(label) == first_label,
                        "New: first appearance in any list", "Carried over from an earlier list"),
         kind = factor(kind, levels = c("Carried over from an earlier list", "New: first appearance in any list"))) |>
  count(label, kind)
write_out(snap, "je_list_snapshots.csv")
snap_tot <- snap |> group_by(label) |> summarise(n = sum(n))

p1 <- ggplot(snap, aes(label, n, fill = kind)) +
  geom_col(width = 0.7) +
  geom_text(aes(label = n), position = position_stack(vjust = 0.5), colour = "white",
            size = 3.4, family = font_family) +
  geom_text(data = snap_tot, aes(label, n, label = sprintf("%d titles", n)), inherit.aes = FALSE,
            vjust = -0.5, size = 3.4, family = font_family) +
  scale_fill_manual(values = c("Carried over from an earlier list" = "#8FA9C4",
                               "New: first appearance in any list" = "#1F4E79"), name = NULL) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.1))) +
  labs(title = "Who counts as a data journal? Seven lists, 2012–2026",
       subtitle = sprintf("Titles in each list, split by whether they appeared in an earlier list (%d distinct titles in total)",
                          n_distinct(membership$title)),
       x = NULL, y = "Journal titles", caption = caption_txt) +
  theme(panel.grid.major.x = element_blank())
save_plot(p1, "je_01_list_snapshots.png", 11, 6)

# ---- 2. 목록별 현재 출판 상태 ----
retention <- membership |>
  count(label, status) |>
  group_by(label) |> mutate(share = n / sum(n), total = sum(n)) |> ungroup()
write_out(retention, "je_list_retention.csv")

p2 <- ggplot(retention, aes(share, fct_rev(label), fill = status)) +
  geom_col(width = 0.7, position = position_stack(reverse = TRUE)) +
  geom_text(aes(label = ifelse(share >= 0.06, n, "")),
            position = position_stack(vjust = 0.5, reverse = TRUE),
            colour = "white", size = 3.3, family = font_family) +
  scale_x_continuous(labels = percent, expand = c(0, 0)) +
  scale_fill_manual(values = status_colors, name = NULL, drop = FALSE) +
  guides(fill = guide_legend(nrow = 2)) +
  labs(title = "What happened to the journals on each list?",
       subtitle = "Titles on each list by their latest data paper in the DOI collection (numbers = journals)",
       x = "Share of the list's titles", y = NULL, caption = caption_txt) +
  theme(panel.grid.major.y = element_blank())
save_plot(p2, "je_02_list_status.png", 11, 6)

# ---- 3. 연도별 진입·이탈과 활동 저널 수 ----
yrs <- year_from:last_year
flows <- tibble(year = yrs) |>
  left_join(journals |> count(year = first, name = "entries"), by = "year") |>
  left_join(journals |> filter(last <= 2024) |> count(year = last, name = "exits"), by = "year") |>
  left_join(journal_years |> count(year, name = "active"), by = "year") |>
  mutate(across(c(entries, exits, active), ~ replace_na(.x, 0L)))
write_out(flows, "je_entries_exits.csv")

flow_long <- flows |>
  transmute(year,
            `Entered (first data paper)` = entries,
            `Left (last data paper, ≤ 2024)` = -exits) |>
  pivot_longer(-year, names_to = "flow", values_to = "n")

p3a <- ggplot(flow_long, aes(year, n, fill = flow)) +
  geom_col(width = 0.8) +
  geom_text(aes(label = ifelse(n == 0, "", abs(n)), vjust = ifelse(n > 0, -0.3, 1.3)),
            size = 2.9, family = font_family, colour = "grey25") +
  geom_hline(yintercept = 0, colour = "grey40") +
  scale_fill_manual(values = c("Entered (first data paper)" = "#2E8B57",
                               "Left (last data paper, ≤ 2024)" = "#B03A2E"), name = NULL) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
  scale_y_continuous(labels = abs, expand = expansion(mult = 0.12)) +
  labs(title = "Data journals entering and leaving, by year",
       subtitle = sprintf(paste0("Entry = year of a journal's first data paper; exit = year of its last one ",
                                 "(only journals with no data paper in 2025–2026). %d journals; ",
                                 "2 Elsevier journals started before %d."), nrow(journals), year_from),
       x = NULL, y = "Journals", caption = caption_txt) +
  theme(panel.grid.major.x = element_blank())
save_plot(p3a, "je_03_entries_exits.png", 11, 6)

p3b <- ggplot(flows, aes(year, active)) +
  geom_col(fill = "#1F4E79", width = 0.8) +
  geom_text(aes(label = active), vjust = -0.4, size = 3, family = font_family) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.1))) +
  labs(title = "Journals publishing at least one data paper each year",
       subtitle = sprintf("%d–%d; %d is a partial year (collected Sep 2026)", year_from, last_year, last_year),
       x = NULL, y = "Active journals", caption = caption_txt) +
  theme(panel.grid.major.x = element_blank())
save_plot(p3b, "je_04_active_journals.png", 11, 5.5)

# ---- 4. 저널별 활동 타임라인 (저널 × 연도) ----
tl <- journal_years |>
  filter(year >= year_from) |>
  inner_join(journals |> select(journal, first, papers, status), by = "journal") |>
  mutate(journal_lbl = sprintf("%s (%s)", str_trunc(journal, 48), comma(papers)))
ord <- journals |>
  mutate(journal_lbl = sprintf("%s (%s)", str_trunc(journal, 48), comma(papers))) |>
  arrange(desc(first), desc(papers)) |> pull(journal_lbl)
tl <- tl |> mutate(journal_lbl = factor(journal_lbl, levels = ord))
spans <- journals |>
  mutate(journal_lbl = factor(sprintf("%s (%s)", str_trunc(journal, 48), comma(papers)), levels = ord),
         x0 = pmax(first, year_from))

p4 <- ggplot() +
  geom_segment(data = spans, aes(x = x0 - 0.4, xend = last + 0.4, y = journal_lbl, yend = journal_lbl,
                                 colour = status), linewidth = 0.4) +
  geom_point(data = tl, aes(year, journal_lbl, size = n, colour = status), alpha = 0.85) +
  scale_size_area(max_size = 4.5, breaks = c(1, 10, 100, 1000), name = "Data papers in year") +
  scale_colour_manual(values = status_colors[1:3], name = NULL) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2), position = "top",
                     sec.axis = dup_axis()) +
  guides(colour = guide_legend(nrow = 1, override.aes = list(size = 3)),
         size = guide_legend(nrow = 1)) +
  labs(title = "Life spans of the journals that publish data papers",
       subtitle = paste0("One row per journal, ordered by year of first data paper (newest at top); ",
                         "dot size = data papers that year; number after title = total data papers"),
       x = NULL, y = NULL, caption = caption_txt) +
  theme(axis.text.y = element_text(size = 6.5),
        panel.grid.major.y = element_line(colour = "grey94"),
        legend.box = "vertical")
save_plot(p4, "je_05_journal_timelines.png", 11, 17)

# ---- 5. 진입 연대(cohort)별 현재 상태 ----
cohort <- journals |>
  mutate(cohort = cut(first, breaks = c(-Inf, 2004, 2009, 2014, 2019, 2023, Inf),
                      labels = c("before 2005", "2005–2009", "2010–2014", "2015–2019",
                                 "2020–2023", "2024–2026"))) |>
  count(cohort, status) |>
  group_by(cohort) |> mutate(total = sum(n)) |> ungroup()
write_out(cohort, "je_cohort_status.csv")
cohort_tot <- cohort |> distinct(cohort, total)

p5 <- ggplot(cohort, aes(cohort, n, fill = status)) +
  geom_col(width = 0.7, position = position_stack(reverse = TRUE)) +
  geom_text(aes(label = n), position = position_stack(vjust = 0.5, reverse = TRUE),
            colour = "white", size = 3.3, family = font_family) +
  geom_text(data = cohort_tot, aes(cohort, total, label = total), inherit.aes = FALSE,
            vjust = -0.5, size = 3.4, family = font_family) +
  scale_fill_manual(values = status_colors[1:3], name = NULL) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.1))) +
  labs(title = "Survival by entry cohort",
       subtitle = "Journals grouped by the year of their first data paper, coloured by their latest data paper",
       x = "Year of first data paper", y = "Journals", caption = caption_txt) +
  theme(panel.grid.major.x = element_blank())
save_plot(p5, "je_06_cohort_survival.png", 10, 5.5)

print(flows, n = Inf)
print(journals |> count(status))
message("done: ", normalizePath(out_dir))
