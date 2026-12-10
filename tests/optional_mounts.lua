-- Lua 5.1: lua tests/optional_mounts.lua <controller.lua>
-- Exercise GET config with optional disk discovery, preserving saved paths.
local response, available, fail_open, block_calls
package.preload['luci.model.uci'] = function()
  return { cursor = function() return {
    foreach = function(_, _, _, cb)
      cb({token='fixture-token', feat_disk_path_selected='/srv/share'})
    end,
  } end }
end
package.preload['luci.sys'] = function() return {} end
package.preload['nixio.fs'] = function() return {
  access = function(path, mode)
    assert(path == '/sbin/block' and mode == 'x')
    return available
  end,
} end
package.preload['luci.http'] = function() return {
  getenv = function() return 'GET' end,
  prepare_content = function() end,
  write = function(value) response=value end,
} end
package.preload['luci.jsonc'] = function() return {stringify=function(v) return v end} end
io.popen = function(cmd)
  if cmd:find('/sbin/block', 1, true) then
    block_calls=block_calls+1
    assert(available, 'must not execute absent block utility')
    if fail_open then return nil end
    local lines={'/dev/sda1: UUID="fixture" MOUNT="/mnt/disk" TYPE="ext4"', '/dev/sdb1: TYPE="ext4"'}
    local i=0
    return {read=function() i=i+1; return lines[i] end, close=function() end}
  end
  assert(cmd:find('/usr/sbin/ddnstod', 1, true))
  return {read=function() return '' end, close=function() end}
end
dofile(assert(arg[1]))
for _, scenario in ipairs({'missing', 'present', 'failed'}) do
  available=scenario~='missing'; fail_open=scenario=='failed'; block_calls=0
  luci.controller.ddnsto.api_config()
  assert(response.ok and response.data.token=='fixture-token')
  assert(response.data.feat_disk_path_selected=='/srv/share')
  assert(block_calls==(available and 1 or 0))
  assert(#response.data.mounts==(scenario=='present' and 1 or 0))
  if scenario=='present' then assert(response.data.mounts[1]=='/mnt/disk') end
end
print('PASS: optional block discovery preserves config for missing, present and failed probes')
