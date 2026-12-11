# schema 可翻译列标记（R2 + F2/F3）

- 列总数：2491；可译：179；不可译：2312
- v1.5.2 证据优先：命中 130 列（含被误判为非字符串列的显示名列）
- 判定顺序：v1.5.2 证据 -> 列名强规则 -> 数据抽样（日期/文件名/URL/JSON/路径/标识符）-> 人工白名单
- 无样本列默认不可译；`[...]` 开头不再单独判 JSON；假名不再整列排除。

## 不可译原因分布

| 原因 | 列数 |
| --- | --- |
| 数据：日期时间 | 51 |
| 数据：标识符/资源名 | 25 |
| 无样本，默认不可译 | 25 |
| 列名规则（banner_image） | 11 |
| 列名规则（icon_filename） | 10 |
| 列名规则（comic_filepath） | 6 |
| 数据：JSON/数组 | 5 |
| 列名规则（rule_param_1） | 3 |
| 列名规则（rule_param_2） | 3 |
| 列名规则（rule_param_3） | 3 |
| 列名规则（param） | 3 |
| 列名规则（image） | 2 |
| 列名规则（comic_file_path） | 2 |
| 列名规则（open_param） | 2 |
| 列名规则（front_image） | 2 |
| 列名规则（custom_parameter） | 2 |
| 列名规则（jacket_path） | 2 |
| 列名规则（arena_point_exchange_group_ids，id 列表） | 1 |
| 列名规则（icon_image_path） | 1 |
| 列名规则（banner_image_path） | 1 |
| 列名规则（jacket_image） | 1 |
| 列名规则（event_point_ids，id 列表） | 1 |
| 列名规则（characteristic1_icon_filename） | 1 |
| 列名规则（characteristic2_icon_filename） | 1 |
| 列名规则（characteristic3_icon_filename） | 1 |
| 列名规则（title_kana，日文读音列） | 1 |
| 列名规则（author_name_kana，日文读音列） | 1 |
| 列名规则（thumbnail_file_path） | 1 |
| 列名规则（release_date） | 1 |
| 列名规则（background_image） | 1 |
| 列名规则（event_button_image） | 1 |
| 列名规则（exchange_button_image） | 1 |
| 列名规则（balloon_file_name） | 1 |
| 列名规则（url） | 1 |
| 列名规则（thumbnail_path） | 1 |
| 列名规则（reward_thumbnail_path） | 1 |
| 列名规则（boss_start_time） | 1 |
| 列名规则（boss_end_time） | 1 |
| 列名规则（speech_param） | 1 |
| 列名规则（characteristic_icon_filename） | 1 |
| 列名规则（bgm_path） | 1 |
| 列名规则（normal_score_path） | 1 |
| 列名规则（hard_score_path） | 1 |
| 列名规则（lunatic_score_path） | 1 |
| 列名规则（series_battle_stage_group_ids，id 列表） | 1 |
| 列名规则（comic_filepath_1） | 1 |
| 列名规则（comic_filepath_2） | 1 |
| 列名规则（comic_filepath_3） | 1 |
| 列名规则（comic_filepath_4） | 1 |
| 列名规则（comic_filepath_5） | 1 |
| 列名规则（file_path） | 1 |
| 列名规则（name_kana，日文读音列） | 1 |

## v1.5.2 已发布中文而按规则会判不可译（F2 覆盖）

| 表 | 列 | 中文格数 | 原判 |
| --- | --- | --- | --- |
| AbilityMaster | name | 442 | 原按数据/列名规则不可译 |
| AbilityMaster | description | 441 | 原按数据/列名规则不可译 |
| AbilityMaster | resist_ability_description | 115 | 原按数据/列名规则不可译 |
| AbilityMaster | element_ability_description | 251 | 原按数据/列名规则不可译 |
| AbilityMaster | barrier_ability_description | 335 | 原按数据/列名规则不可译 |
| AbilityMaster | boost_ability_description | 312 | 原按数据/列名规则不可译 |
| AbilityMaster | purge_ability_description | 191 | 原按数据/列名规则不可译 |
| AbilitySealEffectMaster | name | 186 | 原按数据/列名规则不可译 |
| AbilitySealEffectMaster | description | 186 | 原按数据/列名规则不可译 |
| AbilitySealMaster | name | 75 | 原按数据/列名规则不可译 |
| AbilitySealMaster | description | 75 | 原按数据/列名规则不可译 |
| AchievementMaster | name | 301 | 原按数据/列名规则不可译 |
| AchievementMaster | complete_description | 301 | 原按数据/列名规则不可译 |
| AfkGrowthMaster | name | 55 | 原按数据/列名规则不可译 |
| ArenaEnemyMaster | name | 792 | 原按数据/列名规则不可译 |
| BattlePassMaster | name | 23 | 原按数据/列名规则不可译 |
| BattlePassMissionMaster | name | 284 | 原按数据/列名规则不可译 |
| BgmMaster | name | 92 | 原按数据/列名规则不可译 |
| BgmMaster | original_name | 173 | 原按数据/列名规则不可译 |
| BgmMaster | artist_name | 207 | 原按数据/列名规则不可译 |
| BgmMaster | detail_text | 64 | 原按数据/列名规则不可译 |
| BulletAddonMaster | name | 14 | 原按数据/列名规则不可译 |
| BulletAddonMaster | description | 17 | 原按数据/列名规则不可译 |
| BulletExtraEffectMaster | name | 556 | 原按数据/列名规则不可译 |
| BulletExtraEffectMaster | description | 556 | 原按数据/列名规则不可译 |
| BulletMaster | name | 14470 | 原按数据/列名规则不可译 |
| BulletMaster | description | 1 | 原按数据/列名规则不可译 |
| ChangeCharacteristicExtensionMaster | name | 2 | 原按数据/列名规则不可译 |
| ChangeCharacteristicExtensionMaster | description | 4 | 原按数据/列名规则不可译 |
| ChapterMaster | title | 230 | 原按数据/列名规则不可译 |
| CharacterEpisodeMaster | title | 131 | 原按数据/列名规则不可译 |
| CharacterEpisodeMaster | sub_title | 131 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic1_name | 440 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic1_description | 436 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic2_name | 439 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic2_description | 435 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic3_name | 439 | 原按数据/列名规则不可译 |
| CharacteristicMaster | characteristic3_description | 436 | 原按数据/列名规则不可译 |
| CharacteristicMaster | trust_characteristic_name | 436 | 原按数据/列名规则不可译 |
| CharacteristicMaster | trust_characteristic_description | 436 | 原按数据/列名规则不可译 |
| CharacterQuestChapterMaster | target_name | 216 | 原按数据/列名规则不可译 |
| CharacterQuestMaster | title | 216 | 原按数据/列名规则不可译 |
| CommonStringMaster | japanese_value | 674 | 原按数据/列名规则不可译 |
| CostumeMaster | name | 849 | 原按数据/列名规则不可译 |
| CostumeMaster | description | 866 | 原按数据/列名规则不可译 |
| CostumeShopSubCategoryMaster | display_name | 7 | 原按数据/列名规则不可译 |
| DailyQuestMaster | name | 25 | 原按数据/列名规则不可译 |
| DailyQuestStageMaster | title | 39 | 原按数据/列名规则不可译 |
| DeliveryMaster | name | 1 | 原按数据/列名规则不可译 |
| DeliveryRewardMaster | title_text | 4 | 原按数据/列名规则不可译 |
| DeliveryRewardMaster | content_text | 4 | 原按数据/列名规则不可译 |
| DispatchGroupMaster | description | 5 | 原按数据/列名规则不可译 |
| DispatchMaster | name | 192 | 原按数据/列名规则不可译 |
| DispatchMemoMaster | memo | 280 | 原按数据/列名规则不可译 |
| EnemyMaster | name | 23612 | 原按数据/列名规则不可译 |
| EpisodeMaster | title | 3511 | 原按数据/列名规则不可译 |
| EpisodeMaster | sub_title | 3490 | 原按数据/列名规则不可译 |
| EventMaster | summary | 499 | 原按数据/列名规则不可译 |
| EventMaster | point_description | 180 | 原按数据/列名规则不可译 |
| EventMenuMaster | button_name | 354 | 原按数据/列名规则不可译 |
| ItemMaster | name | 433 | 原按数据/列名规则不可译 |
| ItemMaster | description | 424 | 原按数据/列名规则不可译 |
| MiniGameMaster | category_name | 1 | 原按数据/列名规则不可译 |
| MissionMaster | name | 9106 | 原按数据/列名规则不可译 |
| MissionTabMaster | event_id | 175 | 原按数据/列名规则不可译 |
| MultipleSpiritsWeeklyEnemyMaster | name | 708 | 原按数据/列名规则不可译 |
| MultipleSpiritsWeeklyMaster | title | 87 | 原按数据/列名规则不可译 |
| ObjectMaster | name | 20 | 原按数据/列名规则不可译 |
| ObjectMaster | description | 15 | 原按数据/列名规则不可译 |
| PayShopMaster | name | 6 | 原按数据/列名规则不可译 |
| PayShopMaster | description | 6 | 原按数据/列名规则不可译 |
| PerkMaster | description | 2 | 原按数据/列名规则不可译 |
| PictureCharacteristicGroupMaster | destiny_picture_characteristic_text | 108 | 原按数据/列名规则不可译 |
| PictureCharacteristicGroupMaster | destiny_picture_characteristic_text_max | 108 | 原按数据/列名规则不可译 |
| PointAllocationMaster | name | 134 | 原按数据/列名规则不可译 |
| PointAllocationMaster | description | 134 | 原按数据/列名规则不可译 |
| RaceMaster | name | 227 | 原按数据/列名规则不可译 |
| RaceMaster | description | 93 | 原按数据/列名规则不可译 |
| RaceMaster | alias_name | 228 | 原按数据/列名规则不可译 |
| ReleaseCharacteristicMaster | characteristic_name | 150 | 原按数据/列名规则不可译 |
| ReleaseCharacteristicMaster | characteristic_description | 150 | 原按数据/列名规则不可译 |
| RelicChapterMaster | title | 21 | 原按数据/列名规则不可译 |
| RelicQuestMaster | title | 21 | 原按数据/列名规则不可译 |
| ResistMaster | name | 4181 | 原按数据/列名规则不可译 |
| ResistMaster | description | 481 | 原按数据/列名规则不可译 |
| RhythmGameMusicMaster | title | 2 | 原按数据/列名规则不可译 |
| RhythmGameMusicMaster | info | 1 | 原按数据/列名规则不可译 |
| RogueliteEnemyMaster | name | 252 | 原按数据/列名规则不可译 |
| RogueliteMapMaster | title | 4 | 原按数据/列名规则不可译 |
| RoleCombinationMaster | name | 25 | 原按数据/列名规则不可译 |
| SectionMaster | title | 397 | 原按数据/列名规则不可译 |
| SectionMaster | sub_title | 105 | 原按数据/列名规则不可译 |
| SeriesBattleEnemyMaster | name | 1137 | 原按数据/列名规则不可译 |
| SeriesBattleManageMaster | title | 6 | 原按数据/列名规则不可译 |
| SeriesBattleStageGroupMaster | title | 12 | 原按数据/列名规则不可译 |
| SeriesBattleStageGroupMaster | sub_title | 12 | 原按数据/列名规则不可译 |
| SettingMaster | value | 1 | 原按数据/列名规则不可译 |
| SettingMaster | description | 77 | 原按数据/列名规则不可译 |
| ShotMaster | name | 6908 | 原按数据/列名规则不可译 |
| ShotMaster | description | 2156 | 原按数据/列名规则不可译 |
| ShotMaster | specification | 5080 | 原按数据/列名规则不可译 |
| SkillEffectMaster | name | 433 | 原按数据/列名规则不可译 |
| SkillEffectMaster | description | 29619 | 原按数据/列名规则不可译 |
| SkillInfoMaster | name | 45 | 原按数据/列名规则不可译 |
| SkillMaster | name | 14884 | 原按数据/列名规则不可译 |
| SkillMaster | description | 2616 | 原按数据/列名规则不可译 |
| SkillMaster | reincarnation_level_name | 220 | 原按数据/列名规则不可译 |
| SpecialQuestTreeMaster | folder_title | 4 | 原按数据/列名规则不可译 |
| SpecialRulesEffectMaster | rules_effect_name | 1671 | 原按数据/列名规则不可译 |
| SpecialRulesEffectMaster | description | 1660 | 原按数据/列名规则不可译 |
| SpecialRulesMaster | rules | 860 | 原按数据/列名规则不可译 |
| SpellcardMaster | name | 11376 | 原按数据/列名规则不可译 |
| SpellcardMaster | description | 3855 | 原按数据/列名规则不可译 |
| SpellcardMaster | specification | 2144 | 原按数据/列名规则不可译 |
| TipsMaster | title | 175 | 原按数据/列名规则不可译 |
| TipsMaster | tips_text | 175 | 原按数据/列名规则不可译 |
| TowerMaster | title | 640 | 原按数据/列名规则不可译 |
| TowerMaster | comic_title | 63 | 原按数据/列名规则不可译 |
| UnitMotivationMaster | description | 4 | 原按数据/列名规则不可译 |
| UnitReincarnationReleaseMaster | title | 1447 | 原按数据/列名规则不可译 |
| UnitSpeechMaster | speech_text | 1971 | 原按数据/列名规则不可译 |
| UnitTalkMaster | title | 304 | 原按数据/列名规则不可译 |
| UnitTrustGrowthMaster | description | 5 | 原按数据/列名规则不可译 |
| ValuePackShopMaster | name | 88 | 原按数据/列名规则不可译 |
| ValuePackShopMaster | description | 88 | 原按数据/列名规则不可译 |
| ValuePackShopSubCategoryMaster | display_name | 10 | 原按数据/列名规则不可译 |
| VoiceMaster | voice_text | 28687 | 原按数据/列名规则不可译 |
| VoiceSetMaster | name | 1328 | 原按数据/列名规则不可译 |
| VoiceSetMaster | cast_name | 1017 | 原按数据/列名规则不可译 |
| VoiceTypeMaster | name | 65 | 原按数据/列名规则不可译 |

## 明细（仅不可译）

| 表 | 列 | 原因 |
| --- | --- | --- |
| AbilitySealEffectMaster | icon_filename | 列名规则（icon_filename） |
| AbilitySealMaster | icon_filename | 列名规则（icon_filename） |
| AchievementMaster | image | 列名规则（image） |
| ArenaDailyConfirmRewardMaster | rotate_reward_no_list | 数据：JSON/数组 |
| ArenaPointExchangeMaster | arena_point_exchange_group_ids | 列名规则（arena_point_exchange_group_ids，id 列表） |
| ArenaPointExchangeMaster | start_at | 数据：日期时间 |
| ArenaPointExchangeMaster | end_at | 数据：日期时间 |
| BattleMaster | background | 数据：标识符/资源名 |
| BattleMaster | last_wave_background | 数据：标识符/资源名 |
| BattleMaster | rule_param_1 | 列名规则（rule_param_1） |
| BattleMaster | rule_param_2 | 列名规则（rule_param_2） |
| BattleMaster | rule_param_3 | 列名规则（rule_param_3） |
| BattlePassMaster | icon_image_path | 列名规则（icon_image_path） |
| BattlePassMaster | banner_image_path | 列名规则（banner_image_path） |
| BattlePassMaster | start_at | 数据：日期时间 |
| BattlePassMaster | end_at | 数据：日期时间 |
| BattlePassMissionMaster | param | 列名规则（param） |
| BattlePassMissionMaster | start_at | 数据：日期时间 |
| BattlePassMissionMaster | end_at | 数据：日期时间 |
| BattlePassProductMaster | banner_image | 列名规则（banner_image） |
| BgmMaster | jacket_image | 列名规则（jacket_image） |
| BgmMaster | unit_id | 数据：标识符/资源名 |
| ChangeCharacteristicExtensionMaster | icon_filename | 列名规则（icon_filename） |
| ChapterMaster | event_point_ids | 列名规则（event_point_ids，id 列表） |
| ChapterMaster | start_at | 无样本，默认不可译 |
| CharacterEpisodeMaster | comic_filepath | 列名规则（comic_filepath） |
| CharacteristicExtensionMaster | name | 无样本，默认不可译 |
| CharacteristicExtensionMaster | description | 无样本，默认不可译 |
| CharacteristicExtensionMaster | icon_filename | 列名规则（icon_filename） |
| CharacteristicMaster | characteristic1_icon_filename | 列名规则（characteristic1_icon_filename） |
| CharacteristicMaster | characteristic2_icon_filename | 列名规则（characteristic2_icon_filename） |
| CharacteristicMaster | characteristic3_icon_filename | 列名规则（characteristic3_icon_filename） |
| CharacterQuestMaster | comic_filepath | 列名规则（comic_filepath） |
| ComicMaster | title_kana | 列名规则（title_kana，日文读音列） |
| ComicMaster | author_name_kana | 列名规则（author_name_kana，日文读音列） |
| ComicMaster | thumbnail_file_path | 列名规则（thumbnail_file_path） |
| ComicMaster | comic_file_path | 列名规则（comic_file_path） |
| ComicMaster | release_date | 列名规则（release_date） |
| CommonStringMaster | text_key | 数据：标识符/资源名 |
| CommonStringMaster | chinese_value | 无样本，默认不可译 |
| CommonStringMaster | french_value | 无样本，默认不可译 |
| ConditionalPackGoodsMaster | display_order | 数据：标识符/资源名 |
| ConditionalPackMaster | image | 列名规则（image） |
| CostumeMaster | start_at | 数据：日期时间 |
| CostumeMaster | end_at | 数据：日期时间 |
| CostumeShopMaster | banner_image | 列名规则（banner_image） |
| CostumeShopMaster | start_at | 数据：日期时间 |
| CostumeShopMaster | end_at | 数据：日期时间 |
| CustomBattleMaster | background | 数据：标识符/资源名 |
| CustomBattleMaster | last_wave_background | 数据：标识符/资源名 |
| CustomBattleMaster | rule_param_1 | 列名规则（rule_param_1） |
| CustomBattleMaster | rule_param_2 | 列名规则（rule_param_2） |
| CustomBattleMaster | rule_param_3 | 列名规则（rule_param_3） |
| DailyQuestMaster | start_at | 数据：日期时间 |
| DailyQuestMaster | end_at | 数据：日期时间 |
| DeliveryMaster | banner_image | 列名规则（banner_image） |
| DeliveryMaster | start_at | 数据：日期时间 |
| DeliveryMaster | end_at | 数据：日期时间 |
| DestinyPictureMaster | circle_name | 无样本，默认不可译 |
| DispatchMaster | description | 无样本，默认不可译 |
| DispatchMaster | start_at | 无样本，默认不可译 |
| DispatchMaster | end_at | 无样本，默认不可译 |
| EpisodeMaster | comic_filepath | 列名规则（comic_filepath） |
| EpisodeMaster | open_param | 列名规则（open_param） |
| EventLoginbonusMaster | background_image | 列名规则（background_image） |
| EventLoginbonusMaster | front_image | 列名规则（front_image） |
| EventMaster | param | 列名规则（param） |
| EventMaster | start_at | 数据：日期时间 |
| EventMaster | end_at | 数据：日期时间 |
| EventMaster | point_exchange_end_at | 数据：日期时间 |
| EventMaster | event_button_image | 列名规则（event_button_image） |
| EventMaster | exchange_button_image | 列名规则（exchange_button_image） |
| EventMaster | costume_effect_list | 数据：JSON/数组 |
| EventMenuMaster | banner_image | 列名规则（banner_image） |
| EventMenuMaster | front_image | 列名规则（front_image） |
| EventPointBonusMaster | start_at | 数据：日期时间 |
| EventPointBonusMaster | end_at | 数据：日期时间 |
| EventPointExchangeMaster | exchange_start_at | 数据：日期时间 |
| EventPointExchangeMaster | exchange_end_at | 数据：日期时间 |
| FeatureProductShopMaster | banner_image | 列名规则（banner_image） |
| FeatureProductShopMaster | start_at | 数据：日期时间 |
| FeatureProductShopMaster | end_at | 数据：日期时间 |
| FieldEffectMaster | background | 数据：标识符/资源名 |
| GachaButtonMaster | balloon_file_name | 列名规则（balloon_file_name） |
| GachaMaster | banner_image | 列名规则（banner_image） |
| GachaMaster | start_at | 数据：日期时间 |
| GachaMaster | end_at | 数据：日期时间 |
| GachaPointExchangeMaster | start_at | 数据：日期时间 |
| GachaPointExchangeMaster | end_at | 数据：日期时间 |
| GoldExchangeMaster | start_at | 数据：日期时间 |
| GoldExchangeMaster | end_at | 数据：日期时间 |
| HomeBackgroundMaster | background | 数据：标识符/资源名 |
| HomeBackgroundMaster | start_at | 数据：日期时间 |
| HomeBackgroundMaster | end_at | 数据：日期时间 |
| HomeBannerMaster | banner_image | 列名规则（banner_image） |
| HomeBannerMaster | url | 列名规则（url） |
| HomeBannerMaster | start_at | 数据：日期时间 |
| HomeBannerMaster | end_at | 数据：日期时间 |
| LoadingSettingMaster | start_at | 数据：日期时间 |
| LoadingSettingMaster | end_at | 数据：日期时间 |
| LoginbonusRewardMaster | custom_parameter | 列名规则（custom_parameter） |
| MiniGameMaster | jacket_path | 列名规则（jacket_path） |
| MiniGameMaster | first_clear_reward | 数据：JSON/数组 |
| MissionMaster | param | 列名规则（param） |
| MissionMaster | start_at | 数据：日期时间 |
| MissionMaster | end_at | 数据：日期时间 |
| MissionRewardMaster | custom_parameter | 列名规则（custom_parameter） |
| MultipleSpiritsWeeklyMaster | background | 数据：标识符/资源名 |
| MultipleSpiritsWeeklyMaster | thumbnail_path | 列名规则（thumbnail_path） |
| MultipleSpiritsWeeklyMaster | reward_thumbnail_path | 列名规则（reward_thumbnail_path） |
| MultipleSpiritsWeeklyMaster | start_at | 数据：日期时间 |
| MultipleSpiritsWeeklyMaster | end_at | 数据：日期时间 |
| OrbExchangeMaster | start_at | 数据：日期时间 |
| OrbExchangeMaster | end_at | 数据：日期时间 |
| OrbExchangeSubCategoryMaster | display_name | 无样本，默认不可译 |
| PayShopMaster | banner_image | 列名规则（banner_image） |
| PayShopMaster | start_at | 数据：日期时间 |
| PayShopMaster | end_at | 数据：日期时间 |
| PayShopSubCategoryMaster | display_name | 无样本，默认不可译 |
| PerkMaster | icon_filename | 列名规则（icon_filename） |
| PersonMaster | description | 无样本，默认不可译 |
| PictureMaster | circle_name | 数据：标识符/资源名 |
| PieceExchangeMaster | start_at | 数据：日期时间 |
| PieceExchangeMaster | end_at | 数据：日期时间 |
| PointAllocationMaster | icon_filename | 列名规则（icon_filename） |
| PriceMaster | ios_product_id | 数据：标识符/资源名 |
| PriceMaster | android_product_id | 数据：标识符/资源名 |
| RaidBonusChallengeMaster | name | 无样本，默认不可译 |
| RaidBonusChallengeMaster | icon_filename | 列名规则（icon_filename） |
| RaidBonusChallengeMaster | description | 无样本，默认不可译 |
| RaidManageMaster | title | 无样本，默认不可译 |
| RaidManageMaster | battle_title | 无样本，默认不可译 |
| RaidManageMaster | battle_subtitle | 无样本，默认不可译 |
| RaidPeriodMaster | boss_title | 无样本，默认不可译 |
| RaidPeriodMaster | boss_subtitle | 无样本，默认不可译 |
| RaidPeriodMaster | boss_start_time | 列名规则（boss_start_time） |
| RaidPeriodMaster | boss_end_time | 列名规则（boss_end_time） |
| RaidPeriodMaster | start_at | 无样本，默认不可译 |
| RaidPeriodMaster | end_at | 无样本，默认不可译 |
| RaidRoleBonusMaster | description | 无样本，默认不可译 |
| RaidTelopMaster | template | 无样本，默认不可译 |
| RaidUnitBonusMaster | description | 无样本，默认不可译 |
| RaidUnitBonusMaster | effect_start_at | 无样本，默认不可译 |
| RandomLoginBonusMaster | speech_param | 列名规则（speech_param） |
| ReleaseCharacteristicMaster | characteristic_icon_filename | 列名规则（characteristic_icon_filename） |
| RelicQuestMaster | comic_filepath | 列名规则（comic_filepath） |
| RhythmGameMusicMaster | jacket_path | 列名规则（jacket_path） |
| RhythmGameMusicMaster | bgm_path | 列名规则（bgm_path） |
| RhythmGameMusicMaster | normal_score_path | 列名规则（normal_score_path） |
| RhythmGameMusicMaster | hard_score_path | 列名规则（hard_score_path） |
| RhythmGameMusicMaster | lunatic_score_path | 列名规则（lunatic_score_path） |
| RogueliteAreaMaster | comic_file_path | 列名规则（comic_file_path） |
| RogueliteMapMaster | battle_background | 数据：标识符/资源名 |
| SecretSealMaster | background | 数据：标识符/资源名 |
| SeriesBattleBattleMaster | background | 数据：标识符/资源名 |
| SeriesBattleBattleMaster | last_wave_background | 数据：标识符/资源名 |
| SeriesBattleBattleMaster | rule_param_1 | 列名规则（rule_param_1） |
| SeriesBattleBattleMaster | rule_param_2 | 列名规则（rule_param_2） |
| SeriesBattleBattleMaster | rule_param_3 | 列名规则（rule_param_3） |
| SeriesBattleManageMaster | series_battle_stage_group_ids | 列名规则（series_battle_stage_group_ids，id 列表） |
| SeriesBattleManageMaster | background_stage | 数据：标识符/资源名 |
| SeriesBattleStageGroupMaster | background_departure | 数据：标识符/资源名 |
| SeriesBattleStageGroupMaster | comic_filepath_1 | 列名规则（comic_filepath_1） |
| SeriesBattleStageGroupMaster | comic_filepath_2 | 列名规则（comic_filepath_2） |
| SeriesBattleStageGroupMaster | comic_filepath_3 | 列名规则（comic_filepath_3） |
| SeriesBattleStageGroupMaster | comic_filepath_4 | 列名规则（comic_filepath_4） |
| SeriesBattleStageGroupMaster | comic_filepath_5 | 列名规则（comic_filepath_5） |
| SeriesBattleStageGroupMaster | open_param | 列名规则（open_param） |
| SettingMaster | key | 数据：标识符/资源名 |
| SkillEffectMaster | icon_filename | 列名规则（icon_filename） |
| SkillInfoMaster | icon_filename | 列名规则（icon_filename） |
| SkillMaster | icon_filename | 列名规则（icon_filename） |
| SlotReelMaster | file_path | 列名规则（file_path） |
| SpecialQuestTreeMaster | banner_image | 列名规则（banner_image） |
| TowerMaster | comic_filepath | 列名规则（comic_filepath） |
| TowerMaster | floor_select_banner | 数据：标识符/资源名 |
| TowerMaster | floor_background | 数据：标识符/资源名 |
| UnitMaster | name_kana | 列名规则（name_kana，日文读音列） |
| UnitMaster | symbol_name | 数据：标识符/资源名 |
| UnitReincarnationReleaseMaster | pre_unit_reincarnation_release_id_list | 数据：JSON/数组 |
| UnitReincarnationReleaseMaster | release_function | 数据：JSON/数组 |
| UnitSpeechMaster | emotion | 数据：标识符/资源名 |
| UnitTalkMaster | comic_filepath | 列名规则（comic_filepath） |
| ValuePackShopMaster | banner_image | 列名规则（banner_image） |
| ValuePackShopMaster | start_at | 数据：日期时间 |
| ValuePackShopMaster | end_at | 数据：日期时间 |
| VoiceMaster | emotion | 数据：标识符/资源名 |
| VotivePictureExchangeMaster | start_at | 数据：日期时间 |
| VotivePictureExchangeMaster | end_at | 数据：日期时间 |
| VotivePictureMaster | banner_image | 列名规则（banner_image） |
| VotivePictureMaster | start_at | 数据：日期时间 |
| VotivePictureMaster | end_at | 数据：日期时间 |
