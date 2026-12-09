"""Contrato de metadados de proteção: fatos da API, sem inferir recuperabilidade."""

PROFILE='oci-backups-v1'
TYPES=('Database','PluggableDatabase','AutonomousDatabase','AutonomousContainerDatabase')
COLUMNS=('resource_id','resource_type','display_name','region','compartment_id','compartment_name','parent_id',
         'inventory_state','inventory_detail_status','inventory_observed_at','evaluation_basis',
         'auto_backup_enabled','recovery_window_days','adb_retention_days','long_term_retention_days','long_term_disabled',
         'backup_window','full_backup_window','full_backup_day','destination_types',
         'policy_id','policy_name','policy_state','policy_status','policy_retention_days','retention_lock',
         'config_status','history_status','history_count','latest_backup_state','latest_backup_started','latest_backup_ended',
         'latest_active_ended','failed_backup_count','service_last_backup_at','service_last_failed_at',
         'backups_json','detail_status','source','restore_tested')
BOOLS={'auto_backup_enabled','long_term_disabled','retention_lock','restore_tested'}
INTS={'recovery_window_days','adb_retention_days','long_term_retention_days','policy_retention_days','history_count','failed_backup_count'}
SCHEMA=', '.join(f"{key} {'BOOLEAN' if key in BOOLS else 'BIGINT' if key in INTS else 'VARCHAR'}" for key in COLUMNS)
HISTORY_FIELDS=('backup_id','database_id','display_name','backup_type','state','time_started','time_ended','retention_days','available_until','is_automatic','is_restorable')
