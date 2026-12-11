# schema 可翻译列标记（R2）

- 列总数：2491；可译：189；不可译：2302
- 规则：列名强规则 -> 数据抽样（日期/资源文件名/URL/JSON/路径/标识符/纯假名列）-> 人工白名单

## 不可译原因分布

| 原因 | 列数 |
| --- | --- |
| 数据：标识符/资源名 | 27 |
| 列名规则（start_at） | 27 |
| 列名规则（end_at） | 26 |
| 列名规则（banner_image） | 11 |
| 列名规则（icon_filename） | 10 |
| 数据：官方原文含假名（日文列，不译） | 9 |
| 数据：JSON/数组 | 8 |
| 数据：资源文件名 | 8 |
| 列名规则（rule_param_1） | 3 |
| 列名规则（rule_param_2） | 3 |
| 列名规则（rule_param_3） | 3 |
| 列名规则（param） | 3 |
| 列名规则（image） | 2 |
| 列名规则（comic_file_path） | 2 |
| 列名规则（open_param） | 2 |
| 列名规则（front_image） | 2 |
| 列名规则（jacket_path） | 2 |
| 列名规则（icon_image_path） | 1 |
| 列名规则（banner_image_path） | 1 |
| 列名规则（jacket_image） | 1 |
| 列名规则（characteristic1_icon_filename） | 1 |
| 列名规则（characteristic2_icon_filename） | 1 |
| 列名规则（characteristic3_icon_filename） | 1 |
| 列名规则（title_kana，日文读音列） | 1 |
| 列名规则（author_name_kana，日文读音列） | 1 |
| 列名规则（thumbnail_file_path） | 1 |
| 列名规则（release_date） | 1 |
| 列名规则（background_image） | 1 |
| 列名规则（point_exchange_end_at） | 1 |
| 列名规则（event_button_image） | 1 |
| 列名规则（exchange_button_image） | 1 |
| 列名规则（exchange_start_at） | 1 |
| 列名规则（exchange_end_at） | 1 |
| 列名规则（balloon_file_name） | 1 |
| 列名规则（url） | 1 |
| 列名规则（thumbnail_path） | 1 |
| 列名规则（reward_thumbnail_path） | 1 |
| 列名规则（boss_start_time） | 1 |
| 列名规则（boss_end_time） | 1 |
| 列名规则（effect_start_at） | 1 |
| 列名规则（speech_param） | 1 |
| 列名规则（characteristic_icon_filename） | 1 |
| 列名规则（bgm_path） | 1 |
| 列名规则（normal_score_path） | 1 |
| 列名规则（hard_score_path） | 1 |
| 列名规则（lunatic_score_path） | 1 |
| 列名规则（file_path） | 1 |
| 列名规则（name_kana，日文读音列） | 1 |

## 明细（仅不可译）

| 表 | 列 | 原因 |
| --- | --- | --- |
| AbilitySealEffectMaster | name | 数据：官方原文含假名（日文列，不译） |
| AbilitySealEffectMaster | icon_filename | 列名规则（icon_filename） |
| AbilitySealMaster | icon_filename | 列名规则（icon_filename） |
| AchievementMaster | image | 列名规则（image） |
| ArenaDailyConfirmRewardMaster | rotate_reward_no_list | 数据：JSON/数组 |
| ArenaPointExchangeMaster | arena_point_exchange_group_ids | 数据：标识符/资源名 |
| ArenaPointExchangeMaster | start_at | 列名规则（start_at） |
| ArenaPointExchangeMaster | end_at | 列名规则（end_at） |
| BattleMaster | background | 数据：标识符/资源名 |
| BattleMaster | last_wave_background | 数据：标识符/资源名 |
| BattleMaster | rule_param_1 | 列名规则（rule_param_1） |
| BattleMaster | rule_param_2 | 列名规则（rule_param_2） |
| BattleMaster | rule_param_3 | 列名规则（rule_param_3） |
| BattlePassMaster | icon_image_path | 列名规则（icon_image_path） |
| BattlePassMaster | banner_image_path | 列名规则（banner_image_path） |
| BattlePassMaster | start_at | 列名规则（start_at） |
| BattlePassMaster | end_at | 列名规则（end_at） |
| BattlePassMissionMaster | param | 列名规则（param） |
| BattlePassMissionMaster | start_at | 列名规则（start_at） |
| BattlePassMissionMaster | end_at | 列名规则（end_at） |
| BattlePassProductMaster | banner_image | 列名规则（banner_image） |
| BgmMaster | jacket_image | 列名规则（jacket_image） |
| BgmMaster | unit_id | 数据：标识符/资源名 |
| BulletAddonMaster | description | 数据：官方原文含假名（日文列，不译） |
| BulletExtraEffectMaster | description | 数据：官方原文含假名（日文列，不译） |
| ChangeCharacteristicExtensionMaster | icon_filename | 列名规则（icon_filename） |
| ChapterMaster | start_at | 列名规则（start_at） |
| CharacterEpisodeMaster | comic_filepath | 数据：资源文件名 |
| CharacteristicExtensionMaster | icon_filename | 列名规则（icon_filename） |
| CharacteristicMaster | characteristic1_icon_filename | 列名规则（characteristic1_icon_filename） |
| CharacteristicMaster | characteristic2_icon_filename | 列名规则（characteristic2_icon_filename） |
| CharacteristicMaster | characteristic3_icon_filename | 列名规则（characteristic3_icon_filename） |
| CharacterQuestMaster | comic_filepath | 数据：资源文件名 |
| ComicMaster | title_kana | 列名规则（title_kana，日文读音列） |
| ComicMaster | author_name_kana | 列名规则（author_name_kana，日文读音列） |
| ComicMaster | thumbnail_file_path | 列名规则（thumbnail_file_path） |
| ComicMaster | comic_file_path | 列名规则（comic_file_path） |
| ComicMaster | release_date | 列名规则（release_date） |
| CommonStringMaster | text_key | 数据：标识符/资源名 |
| CommonStringMaster | japanese_value | 数据：官方原文含假名（日文列，不译） |
| ConditionalPackGoodsMaster | display_order | 数据：标识符/资源名 |
| ConditionalPackMaster | image | 列名规则（image） |
| CostumeMaster | start_at | 列名规则（start_at） |
| CostumeMaster | end_at | 列名规则（end_at） |
| CostumeShopMaster | banner_image | 列名规则（banner_image） |
| CostumeShopMaster | start_at | 列名规则（start_at） |
| CostumeShopMaster | end_at | 列名规则（end_at） |
| CustomBattleMaster | background | 数据：标识符/资源名 |
| CustomBattleMaster | last_wave_background | 数据：标识符/资源名 |
| CustomBattleMaster | rule_param_1 | 列名规则（rule_param_1） |
| CustomBattleMaster | rule_param_2 | 列名规则（rule_param_2） |
| CustomBattleMaster | rule_param_3 | 列名规则（rule_param_3） |
| DailyQuestMaster | start_at | 列名规则（start_at） |
| DailyQuestMaster | end_at | 列名规则（end_at） |
| DeliveryMaster | banner_image | 列名规则（banner_image） |
| DeliveryMaster | start_at | 列名规则（start_at） |
| DeliveryMaster | end_at | 列名规则（end_at） |
| DispatchMaster | name | 数据：JSON/数组 |
| DispatchMaster | start_at | 列名规则（start_at） |
| DispatchMaster | end_at | 列名规则（end_at） |
| EpisodeMaster | comic_filepath | 数据：资源文件名 |
| EpisodeMaster | open_param | 列名规则（open_param） |
| EventLoginbonusMaster | background_image | 列名规则（background_image） |
| EventLoginbonusMaster | front_image | 列名规则（front_image） |
| EventMaster | param | 列名规则（param） |
| EventMaster | start_at | 列名规则（start_at） |
| EventMaster | end_at | 列名规则（end_at） |
| EventMaster | point_exchange_end_at | 列名规则（point_exchange_end_at） |
| EventMaster | event_button_image | 列名规则（event_button_image） |
| EventMaster | exchange_button_image | 列名规则（exchange_button_image） |
| EventMaster | costume_effect_list | 数据：JSON/数组 |
| EventMenuMaster | banner_image | 列名规则（banner_image） |
| EventMenuMaster | front_image | 列名规则（front_image） |
| EventPointBonusMaster | start_at | 列名规则（start_at） |
| EventPointBonusMaster | end_at | 列名规则（end_at） |
| EventPointExchangeMaster | exchange_start_at | 列名规则（exchange_start_at） |
| EventPointExchangeMaster | exchange_end_at | 列名规则（exchange_end_at） |
| FeatureProductShopMaster | banner_image | 列名规则（banner_image） |
| FeatureProductShopMaster | start_at | 列名规则（start_at） |
| FeatureProductShopMaster | end_at | 列名规则（end_at） |
| FieldEffectMaster | background | 数据：标识符/资源名 |
| GachaButtonMaster | balloon_file_name | 列名规则（balloon_file_name） |
| GachaMaster | banner_image | 列名规则（banner_image） |
| GachaMaster | start_at | 列名规则（start_at） |
| GachaMaster | end_at | 列名规则（end_at） |
| GachaPointExchangeMaster | start_at | 列名规则（start_at） |
| GachaPointExchangeMaster | end_at | 列名规则（end_at） |
| GoldExchangeMaster | start_at | 列名规则（start_at） |
| GoldExchangeMaster | end_at | 列名规则（end_at） |
| HomeBackgroundMaster | background | 数据：标识符/资源名 |
| HomeBackgroundMaster | start_at | 列名规则（start_at） |
| HomeBackgroundMaster | end_at | 列名规则（end_at） |
| HomeBannerMaster | banner_image | 列名规则（banner_image） |
| HomeBannerMaster | url | 列名规则（url） |
| HomeBannerMaster | start_at | 列名规则（start_at） |
| HomeBannerMaster | end_at | 列名规则（end_at） |
| LoadingSettingMaster | start_at | 列名规则（start_at） |
| LoadingSettingMaster | end_at | 列名规则（end_at） |
| MiniGameMaster | jacket_path | 列名规则（jacket_path） |
| MiniGameMaster | first_clear_reward | 数据：JSON/数组 |
| MissionMaster | param | 列名规则（param） |
| MissionMaster | start_at | 列名规则（start_at） |
| MissionMaster | end_at | 列名规则（end_at） |
| MultipleSpiritsWeeklyMaster | background | 数据：标识符/资源名 |
| MultipleSpiritsWeeklyMaster | thumbnail_path | 列名规则（thumbnail_path） |
| MultipleSpiritsWeeklyMaster | reward_thumbnail_path | 列名规则（reward_thumbnail_path） |
| MultipleSpiritsWeeklyMaster | start_at | 列名规则（start_at） |
| MultipleSpiritsWeeklyMaster | end_at | 列名规则（end_at） |
| OrbExchangeMaster | start_at | 列名规则（start_at） |
| OrbExchangeMaster | end_at | 列名规则（end_at） |
| PayShopMaster | banner_image | 列名规则（banner_image） |
| PayShopMaster | start_at | 列名规则（start_at） |
| PayShopMaster | end_at | 列名规则（end_at） |
| PerkMaster | icon_filename | 列名规则（icon_filename） |
| PersonRelationMaster | description | 数据：官方原文含假名（日文列，不译） |
| PieceExchangeMaster | start_at | 列名规则（start_at） |
| PieceExchangeMaster | end_at | 列名规则（end_at） |
| PointAllocationMaster | icon_filename | 列名规则（icon_filename） |
| PriceMaster | ios_product_id | 数据：标识符/资源名 |
| PriceMaster | android_product_id | 数据：标识符/资源名 |
| RaidBonusChallengeMaster | icon_filename | 列名规则（icon_filename） |
| RaidPeriodMaster | boss_start_time | 列名规则（boss_start_time） |
| RaidPeriodMaster | boss_end_time | 列名规则（boss_end_time） |
| RaidPeriodMaster | start_at | 列名规则（start_at） |
| RaidPeriodMaster | end_at | 列名规则（end_at） |
| RaidUnitBonusMaster | effect_start_at | 列名规则（effect_start_at） |
| RandomLoginBonusMaster | speech_param | 列名规则（speech_param） |
| ReleaseCharacteristicMaster | characteristic_icon_filename | 列名规则（characteristic_icon_filename） |
| RelicQuestMaster | comic_filepath | 数据：资源文件名 |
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
| SeriesBattleManageMaster | series_battle_stage_group_ids | 数据：JSON/数组 |
| SeriesBattleManageMaster | background_stage | 数据：标识符/资源名 |
| SeriesBattleStageGroupMaster | background_departure | 数据：标识符/资源名 |
| SeriesBattleStageGroupMaster | comic_filepath_1 | 数据：资源文件名 |
| SeriesBattleStageGroupMaster | comic_filepath_2 | 数据：资源文件名 |
| SeriesBattleStageGroupMaster | comic_filepath_3 | 数据：资源文件名 |
| SeriesBattleStageGroupMaster | comic_filepath_5 | 数据：标识符/资源名 |
| SeriesBattleStageGroupMaster | open_param | 列名规则（open_param） |
| SettingMaster | key | 数据：标识符/资源名 |
| SettingMaster | value | 数据：标识符/资源名 |
| SettingMaster | description | 数据：官方原文含假名（日文列，不译） |
| ShotMaster | description | 数据：官方原文含假名（日文列，不译） |
| SkillEffectMaster | icon_filename | 列名规则（icon_filename） |
| SkillInfoMaster | icon_filename | 列名规则（icon_filename） |
| SkillMaster | icon_filename | 列名规则（icon_filename） |
| SlotReelMaster | file_path | 列名规则（file_path） |
| SpecialQuestTreeMaster | banner_image | 列名规则（banner_image） |
| TowerMaster | comic_filepath | 数据：资源文件名 |
| TowerMaster | floor_select_banner | 数据：标识符/资源名 |
| TowerMaster | floor_background | 数据：标识符/资源名 |
| UnitMaster | name_kana | 列名规则（name_kana，日文读音列） |
| UnitMaster | symbol_name | 数据：标识符/资源名 |
| UnitReincarnationReleaseMaster | pre_unit_reincarnation_release_id_list | 数据：JSON/数组 |
| UnitReincarnationReleaseMaster | release_function | 数据：JSON/数组 |
| UnitSpeechMaster | emotion | 数据：标识符/资源名 |
| UnitSpellcardReleaseMaster | reset_skill_index_list | 数据：JSON/数组 |
| UnitTalkMaster | title | 数据：官方原文含假名（日文列，不译） |
| ValuePackShopMaster | description | 数据：官方原文含假名（日文列，不译） |
| ValuePackShopMaster | banner_image | 列名规则（banner_image） |
| ValuePackShopMaster | start_at | 列名规则（start_at） |
| ValuePackShopMaster | end_at | 列名规则（end_at） |
| VoiceMaster | emotion | 数据：标识符/资源名 |
| VotivePictureExchangeMaster | start_at | 列名规则（start_at） |
| VotivePictureExchangeMaster | end_at | 列名规则（end_at） |
| VotivePictureMaster | banner_image | 列名规则（banner_image） |
| VotivePictureMaster | start_at | 列名规则（start_at） |
| VotivePictureMaster | end_at | 列名规则（end_at） |
