eventOn(getButtonEvent('查看船票'), () => {
  try {
    const state = getVariables({ type: 'message', message_id: 'latest' }).stat_data;
    const ticket = state?.hasTicket;
    if (typeof ticket !== 'boolean') {
      toastr.warning('这一楼的船票状态还没有就绪。');
      return;
    }
    toastr.info(ticket ? '你手里有一张蓝边船票，可以登船。' : '你还没领票，阿潮在窗口等你。', '当前船票');
  } catch (error) {
    console.warn('船票状态读取失败。', error);
    toastr.warning('船票状态暂时无法读取，请检查变量脚本是否已经加载。');
  }
});
