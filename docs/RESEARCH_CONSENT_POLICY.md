# Research consent policy research-v1

**Participation is optional.** Settings offers an explicit opt-in for secondary skill-performance research and future model development. The ordinary assessment, practice and retention features remain available regardless of the choice. The service records policy version and UTC timestamps in an audit trail. Repeating the same decision does not create another event.

Research can use eligible assessment scores, scope and grade metadata, timing, overlap and recorded practice features collected from the current opt-in date forward. Names, email addresses, credentials, cookies, raw IP addresses, and free-text responses are excluded from exports. Pseudonymous records remain sensitive and can be grouped within an installation.

Withdrawal excludes the account from new runs immediately and invalidates previous local packages conservatively. Account erasure also invalidates older exports where participation was recorded. The database keeps an account-free invalidation timestamp. Run the export check before every reuse or transfer, and cancel a pending handoff if a consent change occurs. Delete stale packages and all known copies, revoke shared access, notify approved custodians to delete their copies, and regenerate if needed. Operators must handle offline copies separately because the application cannot recall or delete them. Policy updates require fresh consent.

Limit exports to authorized operators with access to the development environment and protect the local folder using operating-system permissions and encryption appropriate to its data. Keep it outside Vite and Django static paths. Do not transmit through public links or put the files into Git. [Export operations](DATASET_READINESS.md)

Withdrawals invalidate derived experiments and fitted models. The registry prevents further approval or serving, and operators must delete affected copies. Retraining, if appropriate, requires newly authorized data and eligible holdouts. Deleting a research row does not remove its influence from already fitted parameters. [Model invalidation](ML_MODEL_INVALIDATION.md)
